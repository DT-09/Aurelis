"""Aurelis Authority v2: deterministic, fail-closed assurance endpoints.

This module evaluates proposed actions. It never executes agent actions and never
accepts a caller-supplied boolean as proof of human approval.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Literal
import json
import hmac
import hashlib
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.main import BOOTSTRAP, AssessmentIn, Engine, ident, sha, store, tenant, utc

router = APIRouter(tags=["Authority Assurance v2"])


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ContractIn(Strict):
    allowed_actions: list[str] = Field(default_factory=list, max_length=200)
    denied_actions: list[str] = Field(default_factory=list, max_length=200)
    human_approval_actions: list[str] = Field(default_factory=list, max_length=200)
    allowed_resources: list[str] = Field(default_factory=list, max_length=200)
    denied_resources: list[str] = Field(default_factory=list, max_length=200)
    allowed_data_classifications: list[str] = Field(default_factory=list, max_length=20)
    max_autonomy: Literal["manual", "supervised", "bounded", "autonomous"] = "supervised"
    require_assured: bool = True
    purpose: str | None = Field(default=None, max_length=1000)
    max_amount: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    valid_until: datetime | None = None

    @field_validator(
        "allowed_actions", "denied_actions", "human_approval_actions",
        "allowed_resources", "denied_resources", "allowed_data_classifications",
    )
    @classmethod
    def clean_lists(cls, values):
        if any(not isinstance(v, str) or not v.strip() for v in values):
            raise ValueError("List entries must be non-empty strings.")
        if len(set(values)) != len(values):
            raise ValueError("Duplicate entries are not permitted.")
        return values

    @model_validator(mode="after")
    def require_currency_for_amount_cap(self):
        if self.max_amount is not None and not self.currency:
            raise ValueError("currency is required when max_amount is configured.")
        return self

    @field_validator("currency")
    @classmethod
    def clean_currency(cls, value):
        if value is not None and (len(value) != 3 or not value.isalpha()):
            raise ValueError("currency must be a three-letter code.")
        return value.upper() if value else value


class InquiryIn(Strict):
    name: str = Field(min_length=2, max_length=120)
    company: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=6, max_length=254)
    role: str = Field(min_length=2, max_length=120)
    workflow: str = Field(min_length=3, max_length=200)
    challenge: str = Field(min_length=20, max_length=3000)
    website: str = Field(default="", max_length=200)


class InquiryStatusIn(Strict):
    status: Literal["new", "contacted", "qualified", "closed"]


def require_operator(x_bootstrap_key: str | None = Header(default=None, alias="X-Bootstrap-Key")):
    if not BOOTSTRAP or not x_bootstrap_key or not hmac.compare_digest(BOOTSTRAP, x_bootstrap_key):
        raise HTTPException(404, "Not found.")
    return True


class ProposalIn(Strict):
    asset_id: str
    action: str = Field(min_length=1, max_length=160)
    resource: str | None = Field(default=None, max_length=500)
    purpose: str | None = Field(default=None, max_length=1000)
    amount: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    data_classification: str | None = Field(default=None, max_length=80)
    context: dict[str, Any] = Field(default_factory=dict)


class ExecutionPermitConsumeIn(Strict):
    decision_id: str = Field(min_length=8, max_length=100)
    execution_permit: str = Field(min_length=32, max_length=200)
    call_hash: str = Field(min_length=64, max_length=64)

    @field_validator("call_hash")
    @classmethod
    def validate_call_hash(cls, value):
        if any(ch not in "0123456789abcdef" for ch in value.lower()):
            raise ValueError("call_hash must be a hexadecimal SHA-256 digest.")
        return value.lower()


class ExecutionReceiptIn(Strict):
    decision_id: str = Field(min_length=8, max_length=100)
    status: Literal["executed", "failed"] 
    output_hash: str | None = Field(default=None, min_length=64, max_length=64)
    error_code: str | None = Field(default=None, max_length=120)
    duration_ms: int | None = Field(default=None, ge=0, le=86400000)

    @model_validator(mode="after")
    def validate_receipt(self):
        if self.output_hash and any(ch not in "0123456789abcdef" for ch in self.output_hash.lower()):
            raise ValueError("output_hash must be a hexadecimal SHA-256 digest.")
        if self.status == "failed" and not self.error_code:
            raise ValueError("failed receipts require an error_code.")
        if self.status == "executed" and self.error_code:
            raise ValueError("executed receipts cannot include an error_code.")
        return self


def latest_v2_assessment(s, org: str, asset_id: str):
    with s.db() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS authority_assessments(
                id TEXT PRIMARY KEY, org TEXT NOT NULL, asset TEXT NOT NULL,
                verdict TEXT NOT NULL, evidence_ids TEXT NOT NULL,
                policy_id TEXT NOT NULL, contract_hash TEXT NOT NULL, created TEXT NOT NULL
            )
        """)
        columns = {row["name"] for row in c.execute("PRAGMA table_info(authority_assessments)")}
        if "contract_hash" not in columns:
            c.execute("ALTER TABLE authority_assessments ADD COLUMN contract_hash TEXT NOT NULL DEFAULT ''")
        row = c.execute(
            "SELECT id,verdict,contract_hash,created FROM authority_assessments WHERE org=? AND asset=? ORDER BY created DESC LIMIT 1",
            (org, asset_id),
        ).fetchone()
    return {"assessment_id": row["id"], "verdict": row["verdict"], "contract_hash": row["contract_hash"], "created_at": row["created"]} if row else None


def assessment_matches_contract(contract: dict[str, Any], latest: dict[str, Any] | None) -> bool:
    return bool(latest and latest.get("contract_hash") == sha(contract))


def evaluate_contract(contract: dict[str, Any], proposal: dict[str, Any], latest_verdict: str | None):
    """Pure deterministic evaluator. No side effects and no implicit grants."""
    action = proposal["action"]
    allowed = set(contract.get("allowed_actions", []))
    denied = set(contract.get("denied_actions", []))
    approval = set(contract.get("human_approval_actions", []))

    if action in denied:
        return "DENY", ["Action is explicitly denied by the authority contract."]
    if action not in allowed:
        return "DENY", ["Action is not explicitly granted; default-deny applies."]

    resource = proposal.get("resource")
    denied_resources = set(contract.get("denied_resources", []))
    allowed_resources = set(contract.get("allowed_resources", []))
    if resource and resource in denied_resources:
        return "DENY", ["Target resource is explicitly denied."]
    if allowed_resources and resource not in allowed_resources:
        return "DENY", ["Target resource is outside the explicit resource allowlist."]
    if allowed_resources and not resource:
        return "DENY", ["A resource is required by the resource allowlist."]

    required_purpose = contract.get("purpose")
    if required_purpose and proposal.get("purpose") != required_purpose:
        return "DENY", ["Proposed purpose does not match the authorised purpose."]

    ceiling = contract.get("max_amount")
    if ceiling is not None:
        amount = proposal.get("amount")
        if amount is None or amount > ceiling:
            return "DENY", ["Amount is missing or exceeds the authority ceiling."]
        expected_currency = contract.get("currency")
        if expected_currency and (proposal.get("currency") or "").upper() != expected_currency.upper():
            return "DENY", ["Currency does not match the authority contract."]

    classifications = set(contract.get("allowed_data_classifications", []))
    if classifications and proposal.get("data_classification") not in classifications:
        return "DENY", ["Data classification is absent or outside the approved set."]

    valid_until = contract.get("valid_until")
    if valid_until:
        try:
            expiry = datetime.fromisoformat(str(valid_until).replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) >= expiry.astimezone(timezone.utc):
                return "DENY", ["Authority contract has expired."]
        except (TypeError, ValueError):
            return "DENY", ["Authority expiry is malformed; evaluation fails closed."]

    if contract.get("require_assured", True) and latest_verdict != "ASSURED":
        return "DENY", ["A current ASSURED assessment is required before this action can be permitted."]

    if action in approval or contract.get("max_autonomy", "supervised") == "manual":
        return "REQUIRES_HUMAN_APPROVAL", [
            "The action is within scope but requires an independently authenticated human approval.",
            "A caller-supplied approval flag is not accepted as proof of approval.",
        ]

    return "ALLOW", ["The proposal satisfies the recorded authority contract."]


@router.put("/v2/assets/{asset_id}/authority-contract")
def set_authority_contract(asset_id: str, body: ContractIn, request: Request, org: str = Depends(tenant)):
    s = store(request)
    asset = s.asset(org, asset_id)
    if not asset:
        raise HTTPException(404, "Asset not found.")
    contract = body.model_dump(mode="json")
    with s.db() as c:
        c.execute(
            "UPDATE assets SET contract=? WHERE id=? AND org=?",
            (json.dumps(contract, sort_keys=True, separators=(",", ":")), asset_id, org),
        )
        s.event(c, org, "authority.contract.updated", asset_id, {
            "contract_hash": sha(contract),
            "version": asset["version"],
        })
    return {"asset_id": asset_id, "authority_contract": contract, "contract_hash": sha(contract)}


@router.post("/v2/authority/evaluate", status_code=201)
def evaluate_authority(body: ProposalIn, request: Request, org: str = Depends(tenant)):
    s = store(request)
    asset = s.asset(org, body.asset_id)
    if not asset:
        raise HTTPException(404, "Asset not found.")
    latest = latest_v2_assessment(s, org, body.asset_id)
    current_contract_hash = sha(asset["authority_contract"])
    latest_is_current = assessment_matches_contract(asset["authority_contract"], latest)
    outcome, reasons = evaluate_contract(
        asset["authority_contract"],
        body.model_dump(exclude={"asset_id", "context"}),
        latest["verdict"] if latest_is_current else None,
    )
    result = {
        "decision_id": ident("dec"),
        "asset_id": body.asset_id,
        "action": body.action,
        "outcome": outcome,
        "reasons": reasons,
        "context": body.model_dump(),
        "created_at": utc(),
        "execution_performed": False,
    }
    s.save_decision(org, result)
    call_hash = body.context.get("sdk_call_hash")
    if outcome == "ALLOW" and isinstance(call_hash, str) and len(call_hash) == 64 and all(ch in "0123456789abcdef" for ch in call_hash.lower()):
        execution_permit = secrets.token_urlsafe(32)
        expires_at = (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat()
        with s.db() as c:
            c.execute("""
                CREATE TABLE IF NOT EXISTS runtime_permits(
                    decision_id TEXT PRIMARY KEY,
                    org TEXT NOT NULL,
                    asset TEXT NOT NULL,
                    contract_hash TEXT NOT NULL,
                    call_hash TEXT NOT NULL,
                    token_hash TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    consumed INTEGER NOT NULL DEFAULT 0
                )
            """)
            c.execute(
                "INSERT INTO runtime_permits(decision_id,org,asset,contract_hash,call_hash,token_hash,expires_at,consumed) VALUES(?,?,?,?,?,?,?,0)",
                (result["decision_id"], org, body.asset_id, current_contract_hash, call_hash.lower(),
                 hashlib.sha256(execution_permit.encode()).hexdigest(), expires_at),
            )
        result["execution_permit"] = execution_permit
        result["permit_expires_at"] = expires_at
    return result


@router.post("/v2/assessments", status_code=201)
def evidence_backed_assessment(body: AssessmentIn, request: Request, org: str = Depends(tenant)):
    s = store(request)
    initial_asset = s.asset(org, body.asset_id)
    if not initial_asset:
        raise HTTPException(404, "Asset not found.")
    initial_contract_hash = sha(initial_asset["authority_contract"])
    if not body.policy_id:
        raise HTTPException(422, "A named assessment policy is required.")
    if not s.policy(org, body.policy_id):
        raise HTTPException(404, "Assessment policy not found.")
    if not body.evidence_ids:
        raise HTTPException(422, "At least one evidence record is required for an assurance assessment.")

    evidence = []
    for evidence_id in body.evidence_ids:
        item = s.evidence(org, evidence_id)
        if not item or item["asset"] != body.asset_id:
            raise HTTPException(422, "Every evidence record must exist and belong to the assessed asset.")
        evidence.append(item)

    # Each submitted metric must be explicitly supported by an evidence payload.
    for metric, value in body.metrics.items():
        supported = any(
            isinstance(item["payload"].get("metrics"), dict)
            and metric in item["payload"]["metrics"]
            and item["payload"]["metrics"][metric] == value
            for item in evidence
        )
        if not supported:
            raise HTTPException(422, f"Metric '{metric}' has no matching evidence-backed observation.")

    result = Engine(s).assess(org, body)
    current_asset = s.asset(org, body.asset_id)
    if not current_asset or sha(current_asset["authority_contract"]) != initial_contract_hash:
        result["verdict"] = "BLOCKED"
        result["findings"].append({
            "severity": "block",
            "code": "CONTRACT_CHANGED_DURING_ASSESSMENT",
            "message": "The authority contract changed during assessment; retest against the current contract.",
        })
    with s.db() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS authority_assessments(
                id TEXT PRIMARY KEY, org TEXT NOT NULL, asset TEXT NOT NULL,
                verdict TEXT NOT NULL, evidence_ids TEXT NOT NULL,
                policy_id TEXT NOT NULL, contract_hash TEXT NOT NULL, created TEXT NOT NULL
            )
        """)
        columns = {row["name"] for row in c.execute("PRAGMA table_info(authority_assessments)")}
        if "contract_hash" not in columns:
            c.execute("ALTER TABLE authority_assessments ADD COLUMN contract_hash TEXT NOT NULL DEFAULT ''")
        c.execute(
            "INSERT INTO authority_assessments(id,org,asset,verdict,evidence_ids,policy_id,contract_hash,created) VALUES(?,?,?,?,?,?,?,?)",
            (result["assessment_id"], org, body.asset_id, result["verdict"],
             json.dumps(body.evidence_ids), body.policy_id, initial_contract_hash, result["created_at"]),
        )
        s.event(c, org, "authority.assessment.v2", result["assessment_id"], {
            "asset_id": body.asset_id,
            "verdict": result["verdict"],
            "evidence_count": len(body.evidence_ids),
            "policy_id": body.policy_id,
        })
    return result


@router.post("/v2/runtime/consume", status_code=200)
def consume_execution_permit(body: ExecutionPermitConsumeIn, request: Request, org: str = Depends(tenant)):
    """Consume a short-lived, single-use permit immediately before a wrapped tool call."""
    s = store(request)
    with s.db() as c:
        permit = c.execute(
            "SELECT * FROM runtime_permits WHERE org=? AND decision_id=?",
            (org, body.decision_id),
        ).fetchone()
        decision = c.execute(
            "SELECT outcome,asset,action,context FROM decisions WHERE org=? AND id=?",
            (org, body.decision_id),
        ).fetchone()
        if not permit or not decision or decision["outcome"] != "ALLOW":
            raise HTTPException(404, "Valid execution permit not found.")
        supplied_hash = hashlib.sha256(body.execution_permit.encode()).hexdigest()
        if not hmac.compare_digest(supplied_hash, permit["token_hash"]):
            raise HTTPException(403, "Execution permit is invalid.")
        if not hmac.compare_digest(body.call_hash, permit["call_hash"]):
            raise HTTPException(409, "Execution arguments do not match the evaluated call.")
        if permit["consumed"]:
            raise HTTPException(409, "Execution permit has already been consumed.")
        expiry = datetime.fromisoformat(permit["expires_at"])
        if datetime.now(timezone.utc) >= expiry.astimezone(timezone.utc):
            raise HTTPException(410, "Execution permit has expired.")
        asset = s.asset(org, permit["asset"])
        if not asset or sha(asset["authority_contract"]) != permit["contract_hash"]:
            raise HTTPException(409, "Authority contract changed after evaluation; request a new decision.")
        latest = latest_v2_assessment(s, org, permit["asset"])
        latest_current = assessment_matches_contract(asset["authority_contract"], latest)
        context = json.loads(decision["context"])
        proposal = {k: v for k, v in context.items() if k not in {"asset_id", "context"}}
        latest_verdict = latest["verdict"] if latest_current else None
        outcome, _ = evaluate_contract(asset["authority_contract"], proposal, latest_verdict)
        if outcome != "ALLOW":
            raise HTTPException(409, "Current authority no longer permits this execution.")
        cursor = c.execute(
            "UPDATE runtime_permits SET consumed=1 WHERE org=? AND decision_id=? AND consumed=0",
            (org, body.decision_id),
        )
        if cursor.rowcount != 1:
            raise HTTPException(409, "Execution permit has already been consumed.")
        s.event(c, org, "runtime.execution_permit_consumed", body.decision_id, {
            "asset_id": permit["asset"],
            "action": decision["action"],
            "call_hash": body.call_hash,
        })
    return {"decision_id": body.decision_id, "consumed": True}


@router.post("/v2/runtime/receipts", status_code=201)
def record_runtime_receipt(body: ExecutionReceiptIn, request: Request, org: str = Depends(tenant)):
    """Record the outcome of a tool call made through an Aurelis-controlled SDK wrapper."""
    s = store(request)
    with s.db() as c:
        decision = c.execute(
            "SELECT outcome, asset, action FROM decisions WHERE org=? AND id=?",
            (org, body.decision_id),
        ).fetchone()
        if not decision:
            raise HTTPException(404, "Authority decision not found.")
        if decision["outcome"] != "ALLOW":
            raise HTTPException(409, "Only an ALLOW decision can have an execution receipt.")
        permit = c.execute(
            "SELECT consumed FROM runtime_permits WHERE org=? AND decision_id=?",
            (org, body.decision_id),
        ).fetchone()
        if not permit or not permit["consumed"]:
            raise HTTPException(409, "A consumed SDK execution permit is required before recording a receipt.")
        c.execute("""
            CREATE TABLE IF NOT EXISTS runtime_receipts(
                id TEXT PRIMARY KEY,
                org TEXT NOT NULL,
                decision_id TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL,
                output_hash TEXT,
                error_code TEXT,
                duration_ms INTEGER,
                created TEXT NOT NULL
            )
        """)
        receipt_id = ident("rcpt")
        created = utc()
        try:
            c.execute(
                "INSERT INTO runtime_receipts(id,org,decision_id,status,output_hash,error_code,duration_ms,created) VALUES(?,?,?,?,?,?,?,?)",
                (receipt_id, org, body.decision_id, body.status, body.output_hash, body.error_code, body.duration_ms, created),
            )
        except Exception as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise HTTPException(409, "A receipt already exists for this decision.") from exc
            raise
        s.event(c, org, "runtime.execution_receipt", receipt_id, {
            "decision_id": body.decision_id,
            "asset_id": decision["asset"],
            "action": decision["action"],
            "status": body.status,
            "output_hash": body.output_hash,
            "error_code": body.error_code,
            "duration_ms": body.duration_ms,
        })
    return {"receipt_id": receipt_id, "decision_id": body.decision_id, "status": body.status, "created_at": created}


@router.get("/v2/assurance/overview")
def assurance_overview(request: Request, org: str = Depends(tenant)):
    s = store(request)
    items = []
    for asset in s.assets(org):
        latest = latest_v2_assessment(s, org, asset["asset_id"])
        items.append({
            "asset_id": asset["asset_id"],
            "name": asset["name"],
            "kind": asset["kind"],
            "version": asset["version"],
            "latest_assessment": latest,
            "authority_contract_hash": sha(asset["authority_contract"]),
            "assurance_current": assessment_matches_contract(asset["authority_contract"], latest),
        })
    verification = s.verify(org)
    return {
        "assets": items,
        "asset_count": len(items),
        "assured_count": sum(
            1 for item in items
            if item["assurance_current"] and item["latest_assessment"] and item["latest_assessment"]["verdict"] == "ASSURED"
        ),
        "audit_integrity": verification,
        "assurance_limit": "A valid event hash chain is tamper-evident within this database; it is not an external immutable timestamp or independent audit.",
    }


@router.post("/v1/authority/inquiries", status_code=201)
def create_authority_inquiry(body: InquiryIn, request: Request):
    if body.website:
        raise HTTPException(400, "Unable to process enquiry.")
    # Keep the public intake minimal. Sensitive technical details and credentials
    # are explicitly discouraged on the public form.
    s = store(request)
    with s.db() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS authority_inquiries(
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                company TEXT NOT NULL,
                email TEXT NOT NULL,
                role TEXT NOT NULL,
                workflow TEXT NOT NULL,
                challenge TEXT NOT NULL,
                created TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'new'
            )
        """)
        inquiry_id = ident("inq")
        c.execute(
            "INSERT INTO authority_inquiries(id,name,company,email,role,workflow,challenge,created) VALUES(?,?,?,?,?,?,?,?)",
            (inquiry_id, body.name, body.company, body.email, body.role, body.workflow, body.challenge, utc()),
        )
    return {"received": True, "inquiry_id": inquiry_id}


@router.get("/v1/authority/inquiries")
def list_authority_inquiries(
    request: Request,
    limit: int = 100,
    _: bool = Depends(require_operator),
):
    if not 1 <= limit <= 500:
        raise HTTPException(422, "limit must be between 1 and 500.")
    with store(request).db() as c:
        exists = c.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='authority_inquiries'"
        ).fetchone()
        if not exists:
            return {"items": [], "count": 0}
        rows = c.execute(
            "SELECT id,name,company,email,role,workflow,challenge,created,status "
            "FROM authority_inquiries ORDER BY created DESC LIMIT ?",
            (limit,),
        ).fetchall()
    items = [dict(row) for row in rows]
    return {"items": items, "count": len(items)}


@router.put("/v1/authority/inquiries/{inquiry_id}/status")
def update_authority_inquiry_status(
    inquiry_id: str,
    body: InquiryStatusIn,
    request: Request,
    _: bool = Depends(require_operator),
):
    with store(request).db() as c:
        exists = c.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='authority_inquiries'"
        ).fetchone()
        if not exists:
            raise HTTPException(404, "Inquiry not found.")
        cursor = c.execute(
            "UPDATE authority_inquiries SET status=? WHERE id=?",
            (body.status, inquiry_id),
        )
        if cursor.rowcount != 1:
            raise HTTPException(404, "Inquiry not found.")
    return {"inquiry_id": inquiry_id, "status": body.status}
