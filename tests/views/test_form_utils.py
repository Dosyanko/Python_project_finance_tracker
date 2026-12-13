from schemas.forms import AccountForm, TransactionForm, TxQuery
from views.form_utils import only_strings, validate_values


def test_only_strings():
    assert only_strings({"a": "1", "b": object()}) == {"a": "1"}


def test_valid_account():
    obj, errors = validate_values(AccountForm, {"name": " Карта ", "type": "cash",
                                                "currency": "byn", "initial_balance": "1 200,50"})
    assert errors == {}
    assert obj.name == "Карта"
    assert obj.currency == "BYN"
    assert str(obj.initial_balance) == "1200.50"


def test_errors_by_field():
    obj, errors = validate_values(AccountForm, {"name": "", "type": "bitcoin"})
    assert obj is None
    assert set(errors) == {"name", "type"}


def test_negative_amount_rejected():
    obj, errors = validate_values(TransactionForm, {"account_id": "1", "type": "expense",
                                                    "amount": "-5", "date": "2026-12-01"})
    assert obj is None
    assert errors["amount"] == "Должно быть больше 0"


def test_empty_category_becomes_none():
    obj, _ = validate_values(TransactionForm, {"account_id": "1", "category_id": "", "type": "income",
                                               "amount": "10,5", "date": "2026-12-01"})
    assert obj.category_id is None


def test_tx_query_blank_values():
    q = TxQuery.model_validate({"account": "", "category": "", "month": ""})
    assert q.account is None and q.category is None and q.month is None
