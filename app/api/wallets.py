from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_current_user, get_db
from core.wallet_service import WalletService
from models.user import User
from repositories.wallet_repository import WalletRepository
from schemas.wallet import WalletCreate, WalletResponse, WalletUpdate

router = APIRouter(prefix="/wallets", tags=["wallets"])
wallet_service = WalletService(WalletRepository())


@router.post("", response_model=WalletResponse, status_code=status.HTTP_201_CREATED)
async def create_wallet(
    wallet_in: WalletCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await wallet_service.create_wallet(db, current_user.id, wallet_in)


@router.get("", response_model=list[WalletResponse])
async def get_wallets(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await wallet_service.get_user_wallets(db, current_user.id)


@router.get("/{wallet_id}", response_model=WalletResponse)
async def get_wallet(
    wallet_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await wallet_service.get_wallet(db, wallet_id, current_user.id)


@router.patch("/{wallet_id}", response_model=WalletResponse)
async def update_wallet(
    wallet_id: int,
    wallet_in: WalletUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await wallet_service.update_wallet(db, wallet_id, current_user.id, wallet_in)


@router.delete("/{wallet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_wallet(
    wallet_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await wallet_service.delete_wallet(db, wallet_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
