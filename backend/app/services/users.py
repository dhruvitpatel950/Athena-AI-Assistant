import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from anyio.to_thread import run_sync
from sqlalchemy.exc import IntegrityError
from sqlmodel import delete, func, select, update

from app.adapters import database
from app.adapters.database import LoginSession, User

LOGIN_TIME = timedelta(days=30)


class AlreadyRegistered(Exception):
    pass


class WrongLogin(Exception):
    pass


def _hash(password: str, salt: str) -> str:
    # Slow on purpose, so a stolen database does not give the passwords. Settings from OWASP.
    key = hashlib.scrypt(
        password.encode(), salt=salt.encode(), n=2**15, r=8, p=3, maxmem=64 * 1024 * 1024
    )
    return f"{salt}${key.hex()}"


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def register(username: str, email: str, password: str) -> User:
    """Create a user. The first one gets the built-in user, with everything saved before the login."""
    password_hash = await run_sync(_hash, password, secrets.token_hex(16))
    values = {"display_name": username, "email": email, "password_hash": password_hash}
    no_password = User.password_hash.is_(None)
    first = select(func.min(User.id)).where(no_password).scalar_subquery()
    try:
        async with database.session() as session:
            claimed = await session.exec(
                update(User).where(User.id == first, no_password).values(**values).returning(User)
            )
            user = claimed.scalar_one_or_none()
            if user:
                # Only after a password reset: the old logins must stop.
                await session.exec(delete(LoginSession).where(LoginSession.user_id == user.id))
            else:
                user = User(**values)
                session.add(user)
            await session.commit()
            return user
    except IntegrityError:
        raise AlreadyRegistered from None


async def check(login: str, password: str) -> User:
    """Find the user by username or email. A username never contains an @."""
    column = User.email if "@" in login else User.display_name
    # shortcut: no limit for wrong passwords, add one before other devices can reach Athena
    async with database.session() as session:
        found = await session.exec(select(User).where(func.lower(column) == func.lower(login)))
        user = found.one_or_none()
    if not user or not user.password_hash:
        raise WrongLogin
    salt = user.password_hash.split("$")[0]
    if not secrets.compare_digest(await run_sync(_hash, password, salt), user.password_hash):
        raise WrongLogin
    return user


async def start_session(user_id: int) -> str:
    """Return a secret token for the browser. The database keeps only its hash."""
    token = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    async with database.session() as session:
        await session.exec(delete(LoginSession).where(LoginSession.expires_at < now))
        session.add(
            LoginSession(
                token_hash=_token_hash(token), user_id=user_id, expires_at=now + LOGIN_TIME
            )
        )
        await session.commit()
    return token


async def find(token: str) -> User | None:
    """Return the user of a login that is still valid."""
    async with database.session() as session:
        found = await session.exec(
            select(User)
            .join(LoginSession)
            .where(
                LoginSession.token_hash == _token_hash(token),
                LoginSession.expires_at > datetime.now(UTC),
            )
        )
        return found.one_or_none()


async def end_session(token: str) -> None:
    async with database.session() as session:
        await session.exec(delete(LoginSession).where(LoginSession.token_hash == _token_hash(token)))
        await session.commit()
