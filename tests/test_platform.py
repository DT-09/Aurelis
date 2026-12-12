import os, tempfile
import pytest
from fastapi.testclient import TestClient
from app.main import app, Store

@pytest.fixture
def client(monkeypatch):
    fd,path=tempfile.mkstemp();os.close(fd)
    app.state.store=Store(path)
    monkeypatch.setattr("app.main.BOOTSTRAP","test-bootstrap-secret-with-at-least-32-characters")
    with TestClient(app) as c:yield c
    os.unlink(path)

def boot(c):
    r=c.post("/v1/bootstrap",headers={"X-Bootstrap-Key":"test-bootstrap-secret-with-at-least-32-characters"},json={"organization_name":"Test Org"})
    assert r.status_code==201
    return r.json()
def h(k):return {"X-Aurelis-Key":k}

def test_bootstrap_one_time(client):
    boot(client)
    assert client.post("/v1/bootstrap",headers={"X-Bootstrap-Key":"test-bootstrap-secret-with-at-least-32-characters"},json={"organization_name":"Again"}).status_code==409

def test_default_deny_and_explicit_grant(client):
    org=boot(client);headers=h(org["api_key"])
    a=client.post("/v1/assets",headers=headers,json={"name":"Agent","version":"1","authority_contract":{"allowed_actions":["read"],"denied_actions":["delete"]}}).json()
    def decision(action):return client.post("/v1/authority/authorize",headers=headers,json={"asset_id":a["asset_id"],"action":action}).json()
    assert decision("read")["outcome"]=="ALLOW"
    assert decision("delete")["outcome"]=="DENY"
    assert decision("wire_money")["outcome"]=="DENY"

def test_human_gate_and_audit_chain(client):
    org=boot(client);headers=h(org["api_key"])
    a=client.post("/v1/assets",headers=headers,json={"name":"Publisher","version":"1","authority_contract":{"allowed_actions":["publish"],"human_approval_actions":["publish"]}}).json()
    body={"asset_id":a["asset_id"],"action":"publish"}
    assert client.post("/v1/authority/authorize",headers=headers,json=body).json()["outcome"]=="REQUIRES_HUMAN_APPROVAL"
    assert client.post("/v1/authority/authorize",headers=headers,json={**body,"human_approved":True}).json()["outcome"]=="ALLOW"
    assert client.get("/v1/audit/verify",headers=headers).json()["valid"] is True

def test_policy_evidence_and_assessment(client):
    org=boot(client);headers=h(org["api_key"])
    a=client.post("/v1/assets",headers=headers,json={"name":"Classifier","version":"1"}).json()
    ev=client.post("/v1/evidence",headers=headers,json={"asset_id":a["asset_id"],"evidence_type":"test","source":"ci","payload":{"passed":True}}).json()
    p=client.post("/v1/policies",headers=headers,json={"name":"Quality","rules":[{"metric":"accuracy","operator":"gte","threshold":0.95}]}).json()
    good=client.post("/v1/assessments",headers=headers,json={"asset_id":a["asset_id"],"policy_id":p["policy_id"],"metrics":{"accuracy":0.98},"evidence_ids":[ev["evidence_id"]]}).json()
    bad=client.post("/v1/assessments",headers=headers,json={"asset_id":a["asset_id"],"policy_id":p["policy_id"],"metrics":{"accuracy":0.7}}).json()
    unknown=client.post("/v1/assessments",headers=headers,json={"asset_id":a["asset_id"]}).json()
    assert good["verdict"]=="ASSURED"
    assert bad["verdict"]=="BLOCKED"
    assert unknown["verdict"]=="UNKNOWN"

def test_tenant_scope_and_unauthenticated(client):
    first=boot(client);headers=h(first["api_key"])
    a=client.post("/v1/assets",headers=headers,json={"name":"Private","version":"1"}).json()
    assert client.get("/v1/assets").status_code==401
    assert client.get("/v1/assets/"+a["asset_id"],headers=h("aur_fake.fake")).status_code==401
    assert client.get("/v1/assets/"+a["asset_id"],headers=headers).status_code==200

def test_health(client):
    assert client.get("/health").json()["status"]=="ok"

def test_assurance_gate_blocks_unassured_asset(client):
    org=boot(client);headers=h(org["api_key"])
    a=client.post("/v1/assets",headers=headers,json={
        "name":"Gated agent","version":"1",
        "authority_contract":{"allowed_actions":["execute"],"require_assured":True,"max_autonomy":"bounded"}
    }).json()
    body={"asset_id":a["asset_id"],"action":"execute"}
    denied=client.post("/v1/authority/authorize",headers=headers,json=body).json()
    assert denied["outcome"]=="DENY"
    policy=client.post("/v1/policies",headers=headers,json={
        "name":"Gate policy","rules":[{"metric":"quality","operator":"gte","threshold":0.9}]
    }).json()
    client.post("/v1/assessments",headers=headers,json={
        "asset_id":a["asset_id"],"policy_id":policy["policy_id"],"metrics":{"quality":0.95}
    })
    allowed=client.post("/v1/authority/authorize",headers=headers,json=body).json()
    assert allowed["outcome"]=="ALLOW"

def test_key_rotation_and_revocation(client):
    org=boot(client);old=org["api_key"];headers=h(old)
    replacement=client.post("/v1/keys",headers=headers,json={"name":"replacement"}).json()
    assert replacement["api_key"].startswith("aur_")
    revoked=client.delete("/v1/keys/"+org["key_id"],headers=headers)
    assert revoked.status_code==200
    assert client.get("/v1/assets",headers=h(old)).status_code==401
    assert client.get("/v1/assets",headers=h(replacement["api_key"])).status_code==200
    last=client.delete("/v1/keys/"+replacement["key_id"],headers=h(replacement["api_key"]))
    assert last.status_code==409


def test_public_site_and_workspace_are_separate(client):
    public = client.get("/")
    workspace = client.get("/workspace")
    assert public.status_code == 200
    assert "Aurelis" in public.text
    assert "Give every agent a mandate" in public.text
    assert "Δ\\" in public.text
    assert workspace.status_code == 200
    assert "Assessment workspace" in workspace.text
    assert 'id="apiKey"' in workspace.text
