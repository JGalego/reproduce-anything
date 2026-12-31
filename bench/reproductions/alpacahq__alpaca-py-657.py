from alpaca.broker.requests import CreateAccountRequest
from tests.broker.factories import accounts as factory


def test_create_account_request_sends_cash_interest():
    """cash_interest given to CreateAccountRequest must reach the request payload."""
    request = CreateAccountRequest(
        agreements=factory.create_dummy_agreements(),
        contact=factory.create_dummy_contact(),
        disclosures=factory.create_dummy_disclosures(),
        identity=factory.create_dummy_identity(),
        cash_interest={"USD": {"apr_tier_name": "gold", "status": "ACTIVE"}},
    )

    fields = request.to_request_fields()

    assert "cash_interest" in fields
    assert fields["cash_interest"]["USD"]["apr_tier_name"] == "gold"
