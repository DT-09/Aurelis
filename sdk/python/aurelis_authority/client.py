"""Fail-closed Python tool-call wrapper for Aurelis Authority.

The wrapper evaluates authority before invoking the supplied callable and records
an execution receipt afterwards. It only protects calls routed through this wrapper.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import time
from typing import Any, Callable, Sequence
from urllib.parse import urlparse

import httpx


class AuthorityDenied(RuntimeError):
    """Raised when Aurelis does not return an ALLOW decision."""

    def __init__(self, decision: dict[str, Any]):
        self.decision = decision
        super().__init__(
            f"Aurelis withheld execution: {decision.get('outcome', 'UNKNOWN')} "
            f"({decision.get('decision_id', 'no decision id')})."
        )


class ExecutionReceiptError(RuntimeError):
    """The tool ran or may have run, but Aurelis could not record its receipt."""

    def __init__(self, decision: dict[str, Any], message: str):
        self.decision = decision
        super().__init__(message)


@dataclass(frozen=True)
class ExecutionResult:
    value: Any
    decision: dict[str, Any]
    receipt: dict[str, Any]


class AuthorityClient:
    """Evaluate and gate Python tool calls through Aurelis Authority.

    Example:
        with AuthorityClient("https://aurelis.example", api_key) as authority:
            result = authority.execute(
                asset_id="ast_...",
                action="read_report",
                resource="reports/q1",
                purpose="quarterly_review",
                tool=reports.read,
                tool_args=("q1",),
            )
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        timeout: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ):
        parsed = urlparse(base_url)
        local = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        if parsed.scheme != "https" and not (parsed.scheme == "http" and local):
            raise ValueError("Aurelis base_url must use HTTPS (HTTP is allowed only for localhost).")
        if not parsed.netloc:
            raise ValueError("A valid Aurelis base_url is required.")
        if not api_key or not api_key.startswith("aur_"):
            raise ValueError("A valid Aurelis API key is required.")
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers={"X-Aurelis-Key": api_key, "Content-Type": "application/json"},
            timeout=timeout,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "AuthorityClient":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    @staticmethod
    def _hash_output(value: Any) -> str:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _hash_call(tool: Callable[..., Any], args: Sequence[Any], kwargs: dict[str, Any]) -> str:
        identity = {
            "callable": f"{getattr(tool, '__module__', '')}.{getattr(tool, '__qualname__', type(tool).__qualname__)}",
            "args": list(args),
            "kwargs": kwargs,
        }
        encoded = json.dumps(identity, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def execute(
        self,
        *,
        asset_id: str,
        action: str,
        tool: Callable[..., Any],
        tool_args: Sequence[Any] = (),
        tool_kwargs: dict[str, Any] | None = None,
        resource: str | None = None,
        purpose: str | None = None,
        amount: float | None = None,
        currency: str | None = None,
        data_classification: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> ExecutionResult:
        call_kwargs = tool_kwargs or {}
        call_hash = self._hash_call(tool, tool_args, call_kwargs)
        call_context = dict(context or {})
        call_context["sdk_call_hash"] = call_hash
        proposal = {
            "asset_id": asset_id,
            "action": action,
            "resource": resource,
            "purpose": purpose,
            "amount": amount,
            "currency": currency,
            "data_classification": data_classification,
            "context": call_context,
        }
        # Any connection, authentication, or server error stops execution.
        response = self._client.post("/v2/authority/evaluate", json=proposal)
        response.raise_for_status()
        decision = response.json()
        if decision.get("outcome") != "ALLOW" or not decision.get("execution_permit"):
            raise AuthorityDenied(decision)
        # Consume a short-lived, single-use permit immediately before invocation.
        # If this request fails, the tool is not called.
        consume = self._client.post("/v2/runtime/consume", json={
            "decision_id": decision["decision_id"],
            "execution_permit": decision["execution_permit"],
            "call_hash": call_hash,
        })
        consume.raise_for_status()

        started = time.perf_counter_ns()
        try:
            value = tool(*tool_args, **call_kwargs)
        except Exception as exc:
            duration_ms = (time.perf_counter_ns() - started) // 1_000_000
            receipt = {
                "decision_id": decision["decision_id"],
                "status": "failed",
                "error_code": type(exc).__name__,
                "duration_ms": duration_ms,
            }
            try:
                self._client.post("/v2/runtime/receipts", json=receipt).raise_for_status()
            except httpx.HTTPError as receipt_error:
                raise ExecutionReceiptError(
                    decision,
                    "The tool failed and Aurelis could not record the failure receipt. "
                    "Do not automatically retry the tool call; reconcile its state first.",
                ) from receipt_error
            raise

        duration_ms = (time.perf_counter_ns() - started) // 1_000_000
        receipt = {
            "decision_id": decision["decision_id"],
            "status": "executed",
            "output_hash": self._hash_output(value),
            "duration_ms": duration_ms,
        }
        try:
            receipt_response = self._client.post("/v2/runtime/receipts", json=receipt)
            receipt_response.raise_for_status()
            recorded = receipt_response.json()
        except httpx.HTTPError as receipt_error:
            raise ExecutionReceiptError(
                decision,
                "The tool executed, but Aurelis could not confirm its execution receipt. "
                "Do not automatically retry the tool call; reconcile its state first.",
            ) from receipt_error
        return ExecutionResult(value=value, decision=decision, receipt=recorded)
