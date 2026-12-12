import hashlib

from fastapi.testclient import TestClient

from app.main import Store, app


def seeded_store(tmp_path):
    store = Store(str(tmp_path / "aurelis-test.sqlite3"))
    boot = store.bootstrap("Runtime test")
    return store, boot



def seed_consumed_permit(store, organization_id, decision_id):
    with store.db() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS runtime_permits(
                decision_id TEXT PRIMARY KEY, org TEXT NOT NULL, asset TEXT NOT NULL,
                contract_hash TEXT NOT NULL, call_hash TEXT NOT NULL, token_hash TEXT NOT NULL,
                expires_at TEXT NOT NULL, consumed INTEGER NOT NULL DEFAULT 0
            )
        """)
        c.execute(
            "INSERT INTO runtime_permits(decision_id,org,asset,contract_hash,call_hash,token_hash,expires_at,consumed) VALUES(?,?,?,?,?,?,?,1)",
            (decision_id, organization_id, "ast_test", "contract-hash", "b" * 64,
             hashlib.sha256(b"permit").hexdigest(), "2099-01-01T00:00:00+00:00"),
        )

def test_runtime_receipt_requires_an_allow_decision(tmp_path, monkeypatch):
    store, boot = seeded_store(tmp_path)
    monkeypatch.setattr(app.state, "store", store)
    store.save_decision(boot["organization_id"], {
        "decision_id": "dec_denied_123456",
        "asset_id": "ast_test",
        "action": "delete_customer",
        "outcome": "DENY",
        "reasons": ["Not granted."],
        "context": {},
        "created_at": "2026-12-12T00:00:00+00:00",
    })
    response = TestClient(app).post(
        "/v2/runtime/receipts",
        headers={"X-Aurelis-Key": boot["api_key"]},
        json={"decision_id": "dec_denied_123456", "status": "executed"},
    )
    assert response.status_code == 409


def test_runtime_receipt_is_recorded_in_audit_chain(tmp_path, monkeypatch):
    store, boot = seeded_store(tmp_path)
    monkeypatch.setattr(app.state, "store", store)
    store.save_decision(boot["organization_id"], {
        "decision_id": "dec_allowed_123456",
        "asset_id": "ast_test",
        "action": "read_report",
        "outcome": "ALLOW",
        "reasons": ["Granted."],
        "context": {},
        "created_at": "2026-12-12T00:00:00+00:00",
    })
    seed_consumed_permit(store, boot["organization_id"], "dec_allowed_123456")
    response = TestClient(app).post(
        "/v2/runtime/receipts",
        headers={"X-Aurelis-Key": boot["api_key"]},
        json={
            "decision_id": "dec_allowed_123456",
            "status": "executed",
            "output_hash": "a" * 64,
            "duration_ms": 12,
        },
    )
    assert response.status_code == 201
    assert response.json()["status"] == "executed"
    assert store.verify(boot["organization_id"])["valid"] is True


def test_runtime_receipt_cannot_be_recorded_twice(tmp_path, monkeypatch):
    store, boot = seeded_store(tmp_path)
    monkeypatch.setattr(app.state, "store", store)
    store.save_decision(boot["organization_id"], {
        "decision_id": "dec_once_12345678",
        "asset_id": "ast_test",
        "action": "read_report",
        "outcome": "ALLOW",
        "reasons": ["Granted."],
        "context": {},
        "created_at": "2026-12-12T00:00:00+00:00",
    })
    seed_consumed_permit(store, boot["organization_id"], "dec_once_12345678")
    client = TestClient(app)
    headers = {"X-Aurelis-Key": boot["api_key"]}
    payload = {"decision_id": "dec_once_12345678", "status": "executed"}
    assert client.post("/v2/runtime/receipts", headers=headers, json=payload).status_code == 201
    assert client.post("/v2/runtime/receipts", headers=headers, json=payload).status_code == 409


def test_execution_permit_is_single_use_and_bound_to_call(tmp_path, monkeypatch):
    import hashlib
    from datetime import datetime, timedelta, timezone
    from app.main import sha

    store, boot = seeded_store(tmp_path)
    monkeypatch.setattr(app.state, "store", store)
    contract = {
        "allowed_actions": ["read_report"],
        "denied_actions": [],
        "human_approval_actions": [],
        "allowed_resources": ["reports/q1"],
        "denied_resources": [],
        "allowed_data_classifications": ["internal"],
        "max_autonomy": "autonomous",
        "require_assured": False,
        "purpose": "quarterly_review",
        "max_amount": None,
        "currency": None,
        "valid_until": None,
    }
    asset = store.add_asset(boot["organization_id"], {
        "name": "Agent under test",
        "kind": "agent",
        "version": "1",
        "authority_contract": contract,
        "metadata": {},
    })
    call_hash = "c" * 64
    decision_id = "dec_runtime_123456"
    permit = "p" * 40
    store.save_decision(boot["organization_id"], {
        "decision_id": decision_id,
        "asset_id": asset["asset_id"],
        "action": "read_report",
        "outcome": "ALLOW",
        "reasons": ["Granted."],
        "context": {
            "asset_id": asset["asset_id"],
            "action": "read_report",
            "resource": "reports/q1",
            "purpose": "quarterly_review",
            "amount": None,
            "currency": None,
            "data_classification": "internal",
            "context": {"sdk_call_hash": call_hash},
        },
        "created_at": "2026-12-12T00:00:00+00:00",
    })
    with store.db() as c:
        c.execute("""
            CREATE TABLE runtime_permits(
                decision_id TEXT PRIMARY KEY, org TEXT NOT NULL, asset TEXT NOT NULL,
                contract_hash TEXT NOT NULL, call_hash TEXT NOT NULL, token_hash TEXT NOT NULL,
                expires_at TEXT NOT NULL, consumed INTEGER NOT NULL DEFAULT 0
            )
        """)
        c.execute(
            "INSERT INTO runtime_permits VALUES(?,?,?,?,?,?,?,0)",
            (decision_id, boot["organization_id"], asset["asset_id"], sha(contract),
             call_hash, hashlib.sha256(permit.encode()).hexdigest(),
             (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat()),
        )
    client = TestClient(app)
    headers = {"X-Aurelis-Key": boot["api_key"]}
    payload = {"decision_id": decision_id, "execution_permit": permit, "call_hash": call_hash}
    first = client.post("/v2/runtime/consume", headers=headers, json=payload)
    assert first.status_code == 200
    assert first.json()["consumed"] is True
    second = client.post("/v2/runtime/consume", headers=headers, json=payload)
    assert second.status_code == 409


def test_execution_permit_rejects_changed_contract(tmp_path, monkeypatch):
    import hashlib
    from datetime import datetime, timedelta, timezone
    from app.main import sha

    store, boot = seeded_store(tmp_path)
    monkeypatch.setattr(app.state, "store", store)
    contract = {
        "allowed_actions": ["read_report"], "denied_actions": [],
        "human_approval_actions": [], "allowed_resources": ["reports/q1"],
        "denied_resources": [], "allowed_data_classifications": ["internal"],
        "max_autonomy": "autonomous", "require_assured": False,
        "purpose": "quarterly_review", "max_amount": None, "currency": None,
        "valid_until": None,
    }
    asset = store.add_asset(boot["organization_id"], {
        "name": "Agent under test", "kind": "agent", "version": "1",
        "authority_contract": contract, "metadata": {},
    })
    call_hash, decision_id, permit = "d" * 64, "dec_changed_123456", "q" * 40
    store.save_decision(boot["organization_id"], {
        "decision_id": decision_id, "asset_id": asset["asset_id"],
        "action": "read_report", "outcome": "ALLOW", "reasons": ["Granted."],
        "context": {
            "asset_id": asset["asset_id"], "action": "read_report",
            "resource": "reports/q1", "purpose": "quarterly_review",
            "amount": None, "currency": None, "data_classification": "internal",
            "context": {"sdk_call_hash": call_hash},
        },
        "created_at": "2026-12-12T00:00:00+00:00",
    })
    with store.db() as c:
        c.execute("""
            CREATE TABLE runtime_permits(
                decision_id TEXT PRIMARY KEY, org TEXT NOT NULL, asset TEXT NOT NULL,
                contract_hash TEXT NOT NULL, call_hash TEXT NOT NULL, token_hash TEXT NOT NULL,
                expires_at TEXT NOT NULL, consumed INTEGER NOT NULL DEFAULT 0
            )
        """)
        c.execute(
            "INSERT INTO runtime_permits VALUES(?,?,?,?,?,?,?,0)",
            (decision_id, boot["organization_id"], asset["asset_id"], sha(contract),
             call_hash, hashlib.sha256(permit.encode()).hexdigest(),
             (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat()),
        )
    changed = {**contract, "denied_actions": ["read_report"]}
    with store.db() as c:
        c.execute(
            "UPDATE assets SET contract=? WHERE id=?",
            (__import__("json").dumps(changed, sort_keys=True, separators=(",", ":")), asset["asset_id"]),
        )
    response = TestClient(app).post(
        "/v2/runtime/consume",
        headers={"X-Aurelis-Key": boot["api_key"]},
        json={"decision_id": decision_id, "execution_permit": permit, "call_hash": call_hash},
    )
    assert response.status_code == 409
