from datetime import datetime

from models.password_reset_token import PasswordResetToken
from repositories.base import BaseRepository
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession


class PasswordResetRepository(BaseRepository[PasswordResetToken]):
    def __init__(self) -> None:
        super().__init__(PasswordResetToken)

    async def get_latest_active_by_user(
        self, db: AsyncSession, user_id: int, now: datetime
    ) -> PasswordResetToken | None:
        stmt = (
            select(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > now,
            )
            .order_by(
                PasswordResetToken.created_at.desc(),
                PasswordResetToken.id.desc(),
            )
            .limit(1)
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def invalidate_user_tokens(
        self, db: AsyncSession, user_id: int, used_at: datetime
    ) -> None:
        stmt = (
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=used_at)
        )
        await db.execute(stmt)
        await db.commit()

    async def mark_used(
        self, db: AsyncSession, token: PasswordResetToken, used_at: datetime
    ) -> PasswordResetToken:
        token.used_at = used_at
        db.add(token)
        await db.commit()
        await db.refresh(token)
        return token
