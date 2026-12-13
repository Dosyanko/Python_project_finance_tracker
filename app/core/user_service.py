from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import InvalidCredentialsError, UserAlreadyExistsError
from models.user import User
from repositories.user_repository import UserRepository
from schemas.user import UserCreate, UserLogin

pwd_context = CryptContext(schemes=["bcrypt"])


class UserService:
    def __init__(self, user_repo: UserRepository) -> None:
        self.user_repo = user_repo

    @staticmethod
    def hash_password(password: str) -> str:
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)

    async def register_user(self, db: AsyncSession, user_in: UserCreate) -> User:
        existing_user = await self.user_repo.get_by_email(db, email=user_in.email)
        if existing_user:
            raise UserAlreadyExistsError("Пользователь с таким email уже зарегистрирован")

        hashed_password = self.hash_password(user_in.password)
        user_data = {
            "email": user_in.email,
            "password": hashed_password,
            "name": user_in.name,
        }
        return await self.user_repo.create(db, obj_in=user_data)

    async def authenticate_user(self, db: AsyncSession, user_in: UserLogin) -> User:
        user = await self.user_repo.get_by_email(db, email=user_in.email)
        if not user or not self.verify_password(user_in.password, user.password):
            raise InvalidCredentialsError("Неверный email или пароль")
        return user

    async def get_user_by_id(self, db: AsyncSession, user_id: int) -> User | None:
        return await self.user_repo.get(db, id=user_id)
