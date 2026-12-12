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
