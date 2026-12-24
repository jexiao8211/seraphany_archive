"""Registration, login and tokens."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy.exc import IntegrityError

from ..auth import (
    authenticate,
    create_access_token,
    create_user,
    find_user_by_email,
    read_access_token,
)
from ..dependencies import CurrentUser, DbSession
from ..models import User
from ..schemas import (
    MessageResponse,
    TokenRefresh,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(body: UserCreate, db: DbSession) -> User:
    email_taken = HTTPException(status.HTTP_400_BAD_REQUEST, "Email already registered")
    if find_user_by_email(db, body.email):
        raise email_taken
    try:
        return create_user(db, **body.model_dump())
    except IntegrityError:  # someone registered the same address a moment ago
        raise email_taken from None


@router.post("/login")
def login(body: UserLogin, db: DbSession) -> TokenResponse:
    user = authenticate(db, body.email, body.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    return TokenResponse(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserResponse)
def get_me(user: CurrentUser) -> User:
    return user


@router.post("/logout")
def logout(user: CurrentUser) -> MessageResponse:
    """Tokens are stateless, so the client logs out by discarding its copy."""
    return MessageResponse(message="Successfully logged out")


@router.post("/refresh")
def refresh(body: TokenRefresh, db: DbSession) -> TokenResponse:
    """Swap a token that is still valid for one with a fresh expiry."""
    user_id = read_access_token(body.refresh_token)
    if user_id is None or db.get(User, user_id) is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Could not validate credentials")
    return TokenResponse(access_token=create_access_token(user_id))
