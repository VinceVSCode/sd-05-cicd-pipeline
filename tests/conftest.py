"""Shared test setup: a SQLite test database in a temporary folder, and a logged-in client.

Every table is emptied before each test.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete
from sqlalchemy.orm import Session

from library_api.app import create_app
from library_api.config import Settings
from library_api.db import create_tables, make_engine
from library_api.models import Book, User
from library_api.security import hash_password

SECRET = "test-secret-that-is-long-enough-for-hs256"
PASSWORD = "correct horse battery staple"
# The settings the API reads from the environment or a .env file.
SETTING_NAMES = (
    "DATABASE_URL",
    "JWT_SECRET",
    "TOKEN_MINUTES",
    "LIBRARIAN_USERNAME",
    "LIBRARIAN_PASSWORD",
)


@pytest.fixture(autouse=True)
def no_outside_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Keep every test away from this machine's settings.

    A .env file in the project folder (the Docker quick start makes one) or an
    environment variable would otherwise change the settings the tests build.
    Each test runs in its own empty folder, without those variables.
    """
    for name in SETTING_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture(scope="session")
def database_url(tmp_path_factory: pytest.TempPathFactory) -> str:
    return f"sqlite:///{Path(tmp_path_factory.mktemp('db')) / 'library.db'}"


@pytest.fixture(scope="session")
def engine(database_url: str) -> Iterator[Engine]:
    engine = make_engine(database_url)
    create_tables(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """A session on an empty database."""
    with Session(engine) as session:
        for table in (Book, User):
            session.execute(delete(table))
        session.commit()
        yield session


@pytest.fixture
def settings(database_url: str) -> Settings:
    return Settings(database_url=database_url, jwt_secret=SECRET, token_minutes=30)


@pytest.fixture
def client(settings: Settings, session: Session) -> Iterator[TestClient]:
    app = create_app(settings)
    with TestClient(app) as client:
        yield client
    app.state.engine.dispose()


@pytest.fixture
def librarian(session: Session) -> User:
    user = User(username="librarian", password_hash=hash_password(PASSWORD))
    session.add(user)
    session.commit()
    return user


@pytest.fixture
def auth(client: TestClient, librarian: User) -> dict[str, str]:
    """Headers with a valid token, from the real login endpoint."""
    answer = client.post("/auth/token", data={"username": "librarian", "password": PASSWORD})
    assert answer.status_code == 200, answer.text
    return {"Authorization": f"Bearer {answer.json()['access_token']}"}


def add_book(client: TestClient, auth: dict[str, str], **fields: object) -> dict[str, Any]:
    data = {"isbn": "9780306406157", "title": "Signals", "author": "A. Writer", **fields}
    answer = client.post("/books", json=data, headers=auth)
    assert answer.status_code == 201, answer.text
    book: dict[str, Any] = answer.json()
    return book
