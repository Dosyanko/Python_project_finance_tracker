from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.wallet import Wallet
from repositories.base import BaseRepository


class WalletRepository(BaseRepository[Wallet]):
    def __init__(self) -> None:
        super().__init__(Wallet)

    async def get_user_wallets(self, db: AsyncSession, user_id: int) -> list[Wallet]:
        stmt = select(Wallet).where(Wallet.user_id == user_id)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def get_user_wallet(
        self, db: AsyncSession, wallet_id: int, user_id: int
    ) -> Wallet | None:
        stmt = select(Wallet).where(
            and_(Wallet.id == wallet_id, Wallet.user_id == user_id)
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()
