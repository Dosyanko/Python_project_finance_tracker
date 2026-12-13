from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import WalletNotFoundError
from models.wallet import Wallet
from repositories.wallet_repository import WalletRepository
from schemas.wallet import WalletCreate, WalletUpdate


class WalletService:
    def __init__(self, wallet_repo: WalletRepository) -> None:
        self.wallet_repo = wallet_repo

    async def create_wallet(
        self, db: AsyncSession, user_id: int, wallet_in: WalletCreate
    ) -> Wallet:
        wallet_data = wallet_in.model_dump()
        wallet_data["user_id"] = user_id
        return await self.wallet_repo.create(db, obj_in=wallet_data)

    async def get_user_wallets(self, db: AsyncSession, user_id: int) -> list[Wallet]:
        return await self.wallet_repo.get_user_wallets(db, user_id=user_id)

    async def get_wallet(
        self, db: AsyncSession, wallet_id: int, user_id: int
    ) -> Wallet:
        wallet = await self.wallet_repo.get_user_wallet(
            db, wallet_id=wallet_id, user_id=user_id
        )
        if not wallet:
            raise WalletNotFoundError("Кошелёк не найден")
        return wallet

    async def update_wallet(
        self,
        db: AsyncSession,
        wallet_id: int,
        user_id: int,
        wallet_in: WalletUpdate,
    ) -> Wallet:
        wallet = await self.get_wallet(db, wallet_id=wallet_id, user_id=user_id)
        update_data = wallet_in.model_dump(exclude_unset=True)
        return await self.wallet_repo.update(db, db_obj=wallet, obj_in=update_data)

    async def delete_wallet(
        self, db: AsyncSession, wallet_id: int, user_id: int
    ) -> None:
        wallet = await self.get_wallet(db, wallet_id=wallet_id, user_id=user_id)
        await self.wallet_repo.delete(db, id=wallet.id)
