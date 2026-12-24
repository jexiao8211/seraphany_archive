"""Registration, login, passwords and the customer's own details."""

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError

from .. import emails
from ..auth import (
    authenticate,
    create_password_reset,
    create_session,
    create_user,
    end_session,
    find_user_by_email,
    set_password,
    use_password_reset,
    verify_password,
)
from ..dependencies import SESSION_COOKIE, CurrentUser, DbSession, set_session_cookie
from ..models import User
from ..ratelimit import client_ip, limit
from ..schemas import (
    ForgotPassword,
    MessageResponse,
    PasswordChange,
    ProfileUpdate,
    ResetPassword,
    UserCreate,
    UserLogin,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Accounts"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(body: UserCreate, request: Request, response: Response, db: DbSession) -> User:
    """Create an account and log in to it."""
    limit(db, "register", client_ip(request), tries=10, minutes=60)
    email_taken = HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    if find_user_by_email(db, body.email):
        raise email_taken
    try:
        user = create_user(db, **body.model_dump())
    except IntegrityError:  # someone registered the same address a moment ago
        raise email_taken from None
    set_session_cookie(response, create_session(db, user))
    return user


@router.post("/login", response_model=UserResponse)
def login(body: UserLogin, request: Request, response: Response, db: DbSession) -> User:
    ip, email = client_ip(request), body.email.lower()
    limit(db, "login-ip", ip, tries=50, minutes=15)
    limit(db, "login-pair", f"{ip} {email}", tries=10, minutes=15)
    limit(db, "login-email", email, tries=100, minutes=15)  # guesses spread over many addresses
    user = authenticate(db, body.email, body.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    set_session_cookie(response, create_session(db, user))
    return user


@router.post("/logout")
def logout(request: Request, response: Response, db: DbSession) -> MessageResponse:
    if token := request.cookies.get(SESSION_COOKIE):
        end_session(db, token)
    response.delete_cookie(SESSION_COOKIE)
    return MessageResponse(message="Logged out")


@router.get("/me", response_model=UserResponse)
def get_me(user: CurrentUser) -> User:
    return user


@router.put("/me", response_model=UserResponse)
def update_me(body: ProfileUpdate, user: CurrentUser, db: DbSession) -> User:
    user.first_name, user.last_name = body.first_name, body.last_name
    db.commit()
    return user


@router.post("/change-password")
def change_password(
    body: PasswordChange, user: CurrentUser, response: Response, db: DbSession
) -> MessageResponse:
    limit(db, "change-password", str(user.id), tries=10, minutes=15)
    if not verify_password(user, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your current password is wrong")
    set_password(db, user, body.new_password)
    set_session_cookie(response, create_session(db, user))  # this browser stays logged in
    return MessageResponse(message="Password changed")


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(body: ForgotPassword, request: Request, db: DbSession) -> MessageResponse:
    """Always gives the same answer, so it can't be used to find out who has an account."""
    limit(db, "forgot-ip", client_ip(request), tries=10, minutes=60)
    limit(db, "forgot-email", body.email.lower(), tries=5, minutes=60)
    if user := find_user_by_email(db, body.email):
        emails.queue_password_reset(db, user, create_password_reset(db, user))
        db.commit()
    return MessageResponse(message="If that address has an account, a reset link is on its way.")


@router.post("/reset-password")
def reset_password(body: ResetPassword, request: Request, db: DbSession) -> MessageResponse:
    limit(db, "reset", client_ip(request), tries=20, minutes=60)
    user = use_password_reset(db, body.token)
    if user is None:
        db.commit()
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "This link has expired or was already used"
        )
    set_password(db, user, body.password)
    return MessageResponse(message="Password changed. You can log in now.")
