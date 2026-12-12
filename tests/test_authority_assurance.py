import app.main  # Load the application before importing its mounted router.
from app.authority_assurance import assessment_matches_contract, evaluate_contract


def base_contract(**overrides):
    contract = {
        "allowed_actions": ["read_report"],
        "denied_actions": [],
        "human_approval_actions": [],
        "allowed_resources": ["reports/q1"],
        "denied_resources": [],
        "allowed_data_classifications": ["internal"],
        "max_autonomy": "autonomous",
        "require_assured": True,
        "purpose": "quarterly_review",
        "max_amount": None,
        "currency": None,
        "valid_until": None,
    }
    contract.update(overrides)
    return contract


def proposal(**overrides):
    value = {
        "action": "read_report",
        "resource": "reports/q1",
        "purpose": "quarterly_review",
        "amount": None,
        "currency": None,
        "data_classification": "internal",
    }
    value.update(overrides)
    return value


def test_explicit_deny_overrides_grant():
    result, reasons = evaluate_contract(base_contract(denied_actions=["read_report"]), proposal(), "ASSURED")
    assert result == "DENY"
    assert "explicitly denied" in reasons[0]


def test_unlisted_action_is_default_deny():
    result, _ = evaluate_contract(base_contract(), proposal(action="send_payment"), "ASSURED")
    assert result == "DENY"


def test_missing_assurance_fails_closed():
    result, _ = evaluate_contract(base_contract(), proposal(), None)
    assert result == "DENY"


def test_resource_outside_allowlist_is_denied():
    result, _ = evaluate_contract(base_contract(), proposal(resource="reports/private"), "ASSURED")
    assert result == "DENY"


def test_amount_ceiling_is_enforced():
    result, _ = evaluate_contract(base_contract(max_amount=100, currency="USD"), proposal(amount=101, currency="USD"), "ASSURED")
    assert result == "DENY"


def test_currency_mismatch_is_denied():
    result, _ = evaluate_contract(base_contract(max_amount=100, currency="USD"), proposal(amount=10, currency="EUR"), "ASSURED")
    assert result == "DENY"


def test_approval_is_required_and_cannot_be_self_attested():
    result, reasons = evaluate_contract(base_contract(human_approval_actions=["read_report"]), proposal(), "ASSURED")
    assert result == "REQUIRES_HUMAN_APPROVAL"
    assert any("caller-supplied approval" in reason for reason in reasons)


def test_supervised_autonomy_allows_granted_actions_without_approval():
    result, _ = evaluate_contract(base_contract(max_autonomy="supervised"), proposal(), "ASSURED")
    assert result == "ALLOW"


def test_manual_autonomy_requires_approval():
    result, _ = evaluate_contract(base_contract(max_autonomy="manual"), proposal(), "ASSURED")
    assert result == "REQUIRES_HUMAN_APPROVAL"


def test_fully_in_scope_action_can_be_evaluated_allow():
    result, _ = evaluate_contract(base_contract(), proposal(), "ASSURED")
    assert result == "ALLOW"


def test_expired_contract_is_denied():
    result, _ = evaluate_contract(base_contract(valid_until="2000-01-01T00:00:00+00:00"), proposal(), "ASSURED")
    assert result == "DENY"


def test_authority_v2_routes_are_mounted():
    from app.main import app
    paths = set(app.openapi()["paths"])
    assert "/v2/assets/{asset_id}/authority-contract" in paths
    assert "/v2/assessments" in paths
    assert "/v2/authority/evaluate" in paths
    assert "/v2/assurance/overview" in paths


def test_contract_change_invalidates_previous_assessment():
    contract = base_contract()
    previous = {"contract_hash": "old-hash"}
    assert not assessment_matches_contract(contract, previous)


def test_matching_contract_hash_keeps_assessment_current():
    from app.main import sha
    contract = base_contract()
    previous = {"contract_hash": sha(contract)}
    assert assessment_matches_contract(contract, previous)
