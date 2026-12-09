"""The FastAPI application.

Run it with: uvicorn library_api.app:create_app --factory
The OpenAPI page, where every endpoint can be tried, is at /docs.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, status
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from library_api import __version__
from library_api.config import Settings, get_settings
from library_api.db import create_tables, make_engine
from library_api.deps import SessionDep
from library_api.models import User
from library_api.routers import auth, books
from library_api.security import hash_password

log = logging.getLogger("library_api")

EXAMPLE_SECRET_WARNING = (
    "JWT_SECRET is the example value from .env.example. That is fine on your own "
    "machine, but anyone can read it and make valid tokens: set a long random "
    "JWT_SECRET before this API is reachable by anyone else."
)

DESCRIPTION = """
A small library API. Anyone can read the books; adding, changing and deleting
them needs a librarian's login.

**To try it here:** press **Authorize**, log in with the librarian from `.env`
(`LIBRARIAN_USERNAME` and `LIBRARIAN_PASSWORD`), then call any endpoint.
"""


def ensure_librarian(session: Session, settings: Settings) -> bool:
    """Create the librarian from the settings if it is missing. Return True if created.

    Nothing is created when ``LIBRARIAN_PASSWORD`` is empty, and an existing
    librarian keeps its password.
    """
    if not settings.librarian_password:
        return False
    username = settings.librarian_username
    if session.scalar(select(User.id).where(User.username == username)) is not None:
        return False
    session.add(User(username=username, password_hash=hash_password(settings.librarian_password)))
    session.commit()
    return True


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the app: create the tables and the librarian. The tests pass their own settings."""
    settings = settings or get_settings()
    if settings.uses_example_secret():
        log.warning(EXAMPLE_SECRET_WARNING)
    app = FastAPI(title="Library API", version=__version__, description=DESCRIPTION)
    engine = make_engine(settings.database_url)
    create_tables(engine)
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = sessionmaker(engine, expire_on_commit=False)
    with app.state.sessionmaker() as session:
        if ensure_librarian(session, settings):
            log.warning("Created the librarian '%s'.", settings.librarian_username)

    for module in (auth, books):
        app.include_router(module.router)

    @app.get("/", include_in_schema=False)
    def home() -> RedirectResponse:
        return RedirectResponse("/docs")

    @app.get("/health", tags=["health"])
    def health(session: SessionDep) -> JSONResponse:
        """Report whether the API and its database answer. Used by container probes."""
        try:
            session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return JSONResponse(
                {"status": "error", "database": "unreachable"},
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return JSONResponse({"status": "ok", "database": "ok", "version": __version__})

    return app
