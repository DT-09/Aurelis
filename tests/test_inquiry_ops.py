from fastapi.testclient import TestClient

from app.main import Store, app
import app.authority_assurance as authority


def test_public_inquiry_is_available_only_to_operator(tmp_path, monkeypatch):
    store = Store(str(tmp_path / "inquiries.sqlite3"))
    monkeypatch.setattr(app.state, "store", store)
    monkeypatch.setattr(authority, "BOOTSTRAP", "operator-test-secret")
    client = TestClient(app)

    submitted = client.post("/v1/authority/inquiries", json={
        "name": "Test Buyer",
        "company": "Example Agents",
        "email": "buyer@example.com",
        "role": "CTO",
        "workflow": "Customer support agent",
        "challenge": "We need to verify that our agent cannot update protected customer records.",
    })
    assert submitted.status_code == 201
    inquiry_id = submitted.json()["inquiry_id"]

    assert client.get("/v1/authority/inquiries").status_code == 404
    listed = client.get(
        "/v1/authority/inquiries",
        headers={"X-Bootstrap-Key": "operator-test-secret"},
    )
    assert listed.status_code == 200
    assert listed.json()["count"] == 1
    assert listed.json()["items"][0]["email"] == "buyer@example.com"

    updated = client.put(
        f"/v1/authority/inquiries/{inquiry_id}/status",
        headers={"X-Bootstrap-Key": "operator-test-secret"},
        json={"status": "contacted"},
    )
    assert updated.status_code == 200
    refreshed = client.get(
        "/v1/authority/inquiries",
        headers={"X-Bootstrap-Key": "operator-test-secret"},
    )
    assert refreshed.json()["items"][0]["status"] == "contacted"
