# Aurelis Authority Python SDK

The SDK provides a fail-closed wrapper for Python tool calls. It asks Aurelis to evaluate an action before invoking the local callable. If the decision is not `ALLOW`, the callable is never invoked. After invocation, the SDK posts a receipt containing the outcome, duration and (for successful calls) a SHA-256 hash of the returned value.

## Install

From a checked-out repository:

```bash
pip install httpx
PYTHONPATH=sdk/python python -c "from aurelis_authority import AuthorityClient"
```

## Example

```python
from aurelis_authority import AuthorityClient, AuthorityDenied

with AuthorityClient("https://aurelis.example", "aur_KEY_ID.SECRET") as authority:
    try:
        result = authority.execute(
            asset_id="ast_your_agent",
            action="read_report",
            resource="reports/q1",
            purpose="quarterly_review",
            data_classification="internal",
            tool=report_service.read,
            tool_args=("q1",),
        )
        print(result.value)
        print(result.receipt["receipt_id"])
    except AuthorityDenied as denied:
        print(denied.decision["reasons"])
```

## Required setup

1. Bootstrap an Aurelis organisation and retain its API key in a secret manager.
2. Register the agent as an asset.
3. Set its V2 authority contract.
4. Create an assessment policy and submit evidence-backed observations.
5. Obtain a current `ASSURED` assessment if the contract requires it.
6. Route the relevant Python tool calls through `AuthorityClient.execute`.

## Security boundary

This SDK only governs calls routed through its wrapper. Direct calls, alternate code paths, subprocesses and other services can bypass it. Do not describe an application as protected unless every relevant execution path is routed through a trusted enforcement point and bypass paths have been tested.

A successful tool invocation followed by a failed receipt request is reported as `ExecutionReceiptError`. The tool may already have run. Do not automatically retry; reconcile the underlying system first.

The SDK does not yet provide a generic MCP proxy, provider-specific agent adapters, authenticated human approvals or a sandbox. Use HTTPS for remote Aurelis deployments. Plain HTTP is accepted only for localhost development.
