from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_current_user, get_db
from core.user_service import UserService
from models.user import User
from repositories.user_repository import UserRepository
from schemas.user import UserCreate, UserLogin, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])
user_service = UserService(UserRepository())


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_in: UserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user = await user_service.register_user(db, user_in)
    request.session["user_id"] = user.id
    return user


@router.post("/login", response_model=UserResponse)
async def login(
    user_in: UserLogin,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user = await user_service.authenticate_user(db, user_in)
    request.session["user_id"] = user.id
    return user


@router.post("/logout")
async def logout(request: Request) -> dict[str, str]:
    request.session.clear()
    return {"detail": "Выход выполнен"}


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user
