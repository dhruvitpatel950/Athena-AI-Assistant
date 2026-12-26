from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, StringConstraints

from app.adapters.database import User
from app.services import users

COOKIE = "athena_login"
EMAIL_PART = r"[^@\s\x00-\x1f\x7f]+"

router = APIRouter(prefix="/api/v1/auth")

Token = Annotated[str | None, Cookie(alias=COOKIE)]


Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


def _line(max_length: int, pattern: str = r"^[^\x00-\x1f\x7f]+$") -> StringConstraints:
    return StringConstraints(strip_whitespace=True, max_length=max_length, pattern=pattern)


class Registration(BaseModel):
    # One line of text, because it becomes a part of the instructions for the model.
    # No @, so a username can never look like the email of another person.
    username: Annotated[str, _line(50, r"^[^@\x00-\x1f\x7f]+$")]
    # shortcut: checks only the form, send a confirmation when Athena can send email
    email: Annotated[str, _line(254, rf"^{EMAIL_PART}@{EMAIL_PART}\.{EMAIL_PART}$")]
    password: Password


class Login(BaseModel):
    login: Annotated[str, _line(254)]  # username or email
    password: Password


class Account(BaseModel):
    name: str


async def current_user(token: Token = None) -> User:
    user = await users.find(token) if token else None
    if not user:
        raise HTTPException(401, "Log in first.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


async def _log_in(user: User, response: Response) -> Account:
    # Not "secure": Athena uses http on this machine. Set it when Athena gets HTTPS.
    response.set_cookie(
        COOKIE,
        await users.start_session(user.id),
        max_age=int(users.LOGIN_TIME.total_seconds()),
        httponly=True,
        samesite="strict",
    )
    return Account(name=user.display_name)


@router.post("/register", status_code=201)
async def register(registration: Registration, response: Response) -> Account:
    try:
        user = await users.register(**registration.model_dump())
    except users.AlreadyRegistered:
        raise HTTPException(409, "This username or email already has an account.") from None
    return await _log_in(user, response)


@router.post("/login")
async def log_in(credentials: Login, response: Response) -> Account:
    try:
        user = await users.check(credentials.login, credentials.password)
    except users.WrongLogin:
        raise HTTPException(401, "The username, email, or password is wrong.") from None
    return await _log_in(user, response)


@router.post("/logout", status_code=204)
async def log_out(response: Response, token: Token = None) -> None:
    if token:
        await users.end_session(token)
    response.delete_cookie(COOKIE)


@router.get("/me")
async def get_account(user: CurrentUser) -> Account:
    return Account(name=user.display_name)
