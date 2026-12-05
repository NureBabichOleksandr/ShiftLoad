from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.modules.user.dependencies import CurrentUser, get_users_service
from app.modules.user.schemas import (
    LoginRequest,
    PasswordChangeRequest,
    TokenResponse,
    UserCreate,
    UserRead,
    UserUpdate,
)
from app.modules.user.service import UsersService

router = APIRouter(prefix="/users", tags=["users"])

Service = Annotated[UsersService, Depends(get_users_service)]


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a user account",
)
async def register(data: UserCreate, service: Service) -> UserRead:
    return UserRead.model_validate(await service.register(data))


@router.post("/login", response_model=TokenResponse, summary="Log in and get an access token")
async def login(data: LoginRequest, service: Service) -> TokenResponse:
    token, expires_in = await service.login(data)
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserRead, summary="Get my profile")
async def get_me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)


@router.patch("/me", response_model=UserRead, summary="Update my profile")
async def update_me(data: UserUpdate, user: CurrentUser, service: Service) -> UserRead:
    return UserRead.model_validate(await service.update_profile(user, data))


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT, summary="Change my password")
async def change_password(data: PasswordChangeRequest, user: CurrentUser, service: Service) -> None:
    await service.change_password(user, data)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT, summary="Delete my account")
async def delete_me(user: CurrentUser, service: Service) -> None:
    await service.delete_account(user)
