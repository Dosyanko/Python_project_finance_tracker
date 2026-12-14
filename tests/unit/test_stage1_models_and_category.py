import json
import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import configure_mappers
from starlette.requests import Request

APP_DIR = Path(__file__).resolve().parents[2] / "app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import main
import models
from core.category_service import CategoryService
from core.exceptions import (
    CategoryAlreadyExistsError,
    CategoryInUseError,
    ConflictError,
)
from models import Budget, Category, PasswordResetToken, Transaction, User, Wallet
from schemas.category import CategoryUpdate
from schemas.wallet import WalletCreate, WalletResponse, WalletUpdate


def test_models_mappers_and_stage1_columns():
    configure_mappers()

    assert models.__all__ == [
        "Base",
        "Budget",
        "Category",
        "PasswordResetToken",
        "Transaction",
        "User",
        "Wallet",
    ]
    assert "account_type" in Wallet.__table__.columns
    assert "currency" in Wallet.__table__.columns
    assert "type" not in Wallet.__table__.columns

    tz_columns = [
        User.__table__.columns["created_at"],
        Wallet.__table__.columns["last_audit"],
        Transaction.__table__.columns["date"],
        Budget.__table__.columns["start_date"],
        Budget.__table__.columns["end_date"],
        PasswordResetToken.__table__.columns["expires_at"],
        PasswordResetToken.__table__.columns["used_at"],
        PasswordResetToken.__table__.columns["created_at"],
    ]
    for column in tz_columns:
        assert column.type.timezone is True


@pytest.mark.parametrize("account_type", ["cash", "card"])
def test_wallet_create_accepts_cash_and_card(account_type: str):
    wallet = WalletCreate(
        name="Основной",
        balance=Decimal("100.00"),
        account_type=account_type,
        currency=" usd ",
    )
    assert wallet.account_type == account_type
    assert wallet.currency == "USD"


def test_wallet_schemas_validation_errors():
    with pytest.raises(PydanticValidationError):
        WalletCreate(name="Счёт", account_type="crypto")

    with pytest.raises(PydanticValidationError):
        WalletCreate(name="Счёт", balance=Decimal("-1.00"))

    with pytest.raises(PydanticValidationError):
        WalletCreate(name="Счёт", currency="12$")

    with pytest.raises(PydanticValidationError):
        WalletCreate(name="Счёт", currency="РУБ")

    update = WalletUpdate(account_type="cash", currency="eur")
    assert update.account_type == "cash"
    assert update.currency == "EUR"

    with pytest.raises(PydanticValidationError):
        WalletUpdate(account_type="other")

    response_fields = set(WalletResponse.model_fields)
    assert {"id", "user_id", "name", "balance", "account_type", "currency", "last_audit"} <= response_fields
    assert "type" not in response_fields


@pytest.mark.asyncio
async def test_delete_category_blocks_when_in_use():
    category = Category(id=10, name="Продукты", type="expense")
    repo = MagicMock()
    repo.get = AsyncMock(return_value=category)
    repo.is_in_use = AsyncMock(return_value=True)
    repo.delete = AsyncMock()
    db = AsyncMock()

    service = CategoryService(repo)
    with pytest.raises(CategoryInUseError) as exc_info:
        await service.delete_category(db, category_id=10)

    assert isinstance(exc_info.value, ConflictError)
    repo.delete.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_category_succeeds_when_unused():
    category = Category(id=11, name="Подарки", type="expense")
    repo = MagicMock()
    repo.get = AsyncMock(return_value=category)
    repo.is_in_use = AsyncMock(return_value=False)
    repo.delete = AsyncMock()
    db = AsyncMock()

    service = CategoryService(repo)
    await service.delete_category(db, category_id=11)

    repo.delete.assert_awaited_once_with(db, id=11)


@pytest.mark.asyncio
async def test_delete_category_rolls_back_on_integrity_error():
    category = Category(id=12, name="Транспорт", type="expense")
    repo = MagicMock()
    repo.get = AsyncMock(return_value=category)
    repo.is_in_use = AsyncMock(return_value=False)
    repo.delete = AsyncMock(side_effect=IntegrityError("DELETE", {}, Exception("fk")))
    db = AsyncMock()

    service = CategoryService(repo)
    with pytest.raises(CategoryInUseError):
        await service.delete_category(db, category_id=12)

    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_category_guards_duplicate_name_and_in_use_type():
    category = Category(id=5, name="Еда", type="expense")
    repo = MagicMock()
    repo.get = AsyncMock(return_value=category)
    repo.get_by_name = AsyncMock(return_value=Category(id=6, name="Такси", type="expense"))
    repo.is_in_use = AsyncMock(return_value=True)
    repo.update = AsyncMock()
    db = AsyncMock()

    service = CategoryService(repo)

    with pytest.raises(CategoryAlreadyExistsError):
        await service.update_category(db, category_id=5, category_in=CategoryUpdate(name="Такси"))

    with pytest.raises(CategoryInUseError):
        await service.update_category(db, category_id=5, category_in=CategoryUpdate(type="income"))

    repo.update.assert_not_awaited()


@pytest.mark.asyncio
async def test_category_in_use_exception_returns_http_409():
    request = Request({"type": "http", "method": "DELETE", "path": "/categories/10", "headers": []})
    response = await main.app_exception_handler(
        request, CategoryInUseError("Категория используется")
    )

    assert response.status_code == 409
    assert json.loads(response.body.decode("utf-8")) == {"detail": "Категория используется"}
