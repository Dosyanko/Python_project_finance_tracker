from datetime import datetime
from sqlalchemy import ForeignKey, DateTime, Integer, String, Numeric, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[int] = mapped_column(Integer, primary_key = True, autoincrement = True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable = False)
    name: Mapped[str] = mapped_column(String(255), nullable = False)
    balance: Mapped[float] = mapped_column(Numeric(15, 2), default=0, nullable=False)
    type: Mapped[str] = mapped_column(String(3), default="BYN", nullable=False)
    last_audit:Mapped[datetime] = mapped_column(DateTime,server_default = func.now(),nullable=False)

    user = relationship("User", back_populates="accounts")