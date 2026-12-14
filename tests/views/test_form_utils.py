from schemas.web_forms import BudgetForm, TransactionForm, TxQuery, WalletForm
from views.form_utils import only_strings, validate_values


def test_only_strings():
    assert only_strings({"a": "1", "b": object()}) == {"a": "1"}


def test_valid_wallet():
    obj, errors = validate_values(WalletForm, {"name": " Карта ", "currency": "byn",
                                               "balance": "1 200,50"})
    assert errors == {}
    assert obj.name == "Карта"
    assert obj.currency == "BYN"
    assert str(obj.balance) == "1200.50"


def test_errors_by_field():
    obj, errors = validate_values(WalletForm, {"name": "", "currency": "bitcoin"})
    assert obj is None
    assert set(errors) == {"name", "currency"}


def test_negative_amount_rejected():
    obj, errors = validate_values(TransactionForm, {"wallet_id": "1", "category_id": "2",
                                                    "transaction_type": "expense",
                                                    "amount": "-5", "date": "2026-12-01"})
    assert obj is None
    assert errors["amount"] == "Должно быть больше 0"


def test_category_required():
    obj, errors = validate_values(TransactionForm, {"wallet_id": "1", "category_id": "",
                                                    "transaction_type": "income",
                                                    "amount": "10,5", "date": "2026-12-01"})
    assert obj is None
    assert "category_id" in errors


def test_budget_dates_order():
    obj, errors = validate_values(BudgetForm, {"category_id": "1", "amount": "100",
                                               "start_date": "2026-12-31",
                                               "end_date": "2026-12-01"})
    assert obj is None
    assert errors["end_date"] == "Дата окончания раньше даты начала"


def test_tx_query_blank_values():
    q = TxQuery.model_validate({"wallet": "", "category": "", "type": "", "date_from": ""})
    assert q.wallet is None and q.category is None and q.type is None and q.date_from is None
