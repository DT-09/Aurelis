import json

import httpx
import pytest

from sdk.python.aurelis_authority import AuthorityClient, AuthorityDenied, ExecutionReceiptError


API_KEY = "aur_testid.testsecret"


def make_client(handler):
    return AuthorityClient(
        "http://localhost:8000",
        API_KEY,
        transport=httpx.MockTransport(handler),
    )


def test_denied_action_never_invokes_tool():
    calls = []
    def handler(request):
        assert request.url.path == "/v2/authority/evaluate"
        return httpx.Response(201, json={"decision_id": "dec_12345678", "outcome": "DENY"})
    with make_client(handler) as client:
        with pytest.raises(AuthorityDenied):
            client.execute(asset_id="ast_1", action="delete_customer", tool=lambda: calls.append("ran"))
    assert calls == []


def test_allowed_action_executes_and_records_receipt():
    seen = []
    def handler(request):
        seen.append(request.url.path)
        if request.url.path == "/v2/authority/evaluate":
            return httpx.Response(201, json={"decision_id": "dec_12345678", "outcome": "ALLOW"})
        payload = json.loads(request.content)
        assert payload["decision_id"] == "dec_12345678"
        assert payload["status"] == "executed"
        assert len(payload["output_hash"]) == 64
        return httpx.Response(201, json={"receipt_id": "rcpt_1", "status": "executed"})
    with make_client(handler) as client:
        result = client.execute(
            asset_id="ast_1",
            action="read_report",
            resource="reports/q1",
            purpose="quarterly_review",
            tool=lambda report_id: {"report": report_id},
            tool_args=("q1",),
        )
    assert result.value == {"report": "q1"}
    assert result.receipt["status"] == "executed"
    assert seen == ["/v2/authority/evaluate", "/v2/runtime/receipts"]


def test_tool_failure_is_recorded_before_original_error_is_raised():
    receipts = []
    def handler(request):
        if request.url.path == "/v2/authority/evaluate":
            return httpx.Response(201, json={"decision_id": "dec_12345678", "outcome": "ALLOW"})
        receipts.append(json.loads(request.content))
        return httpx.Response(201, json={"receipt_id": "rcpt_2", "status": "failed"})
    def broken_tool():
        raise ValueError("tool failed")
    with make_client(handler) as client:
        with pytest.raises(ValueError, match="tool failed"):
            client.execute(asset_id="ast_1", action="read_report", tool=broken_tool)
    assert receipts[0]["status"] == "failed"
    assert receipts[0]["error_code"] == "ValueError"


def test_receipt_failure_after_execution_is_explicit_and_not_retried():
    requests = []
    def handler(request):
        requests.append(request.url.path)
        if request.url.path == "/v2/authority/evaluate":
            return httpx.Response(201, json={"decision_id": "dec_12345678", "outcome": "ALLOW"})
        return httpx.Response(503)
    with make_client(handler) as client:
        with pytest.raises(ExecutionReceiptError):
            client.execute(asset_id="ast_1", action="read_report", tool=lambda: "done")
    assert requests == ["/v2/authority/evaluate", "/v2/runtime/receipts"]


def test_sdk_requires_secure_remote_transport():
    with pytest.raises(ValueError, match="HTTPS"):
        AuthorityClient("http://example.com", API_KEY)
