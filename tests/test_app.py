"""The health endpoint, the OpenAPI page, the settings, and what happens at start-up."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from conftest import SECRET
from library_api import __version__
from library_api.app import EXAMPLE_SECRET_WARNING, create_app
from library_api.config import EXAMPLE_JWT_SECRET, Settings
from library_api.db import make_engine
from library_api.models import User
from library_api.security import verify_password


def test_health_reports_ok_and_the_version(client: TestClient) -> None:
    answer = client.get("/health")
    assert answer.status_code == 200
    assert answer.json() == {"status": "ok", "database": "ok", "version": __version__}


def test_health_reports_503_when_the_database_is_unreachable(
    client: TestClient, tmp_path: Path
) -> None:
    missing = make_engine(f"sqlite:///{tmp_path / 'no-such-folder' / 'library.db'}")
    client.app.state.sessionmaker = sessionmaker(missing)  # type: ignore[attr-defined]
    answer = client.get("/health")
    missing.dispose()
    assert answer.status_code == 503
    assert answer.json() == {"status": "error", "database": "unreachable"}


def test_the_openapi_page_is_served(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    assert client.get("/", follow_redirects=False).headers["location"] == "/docs"
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/books", "/books/{book_id}", "/auth/token", "/health"} == set(paths)


def test_a_short_jwt_secret_is_refused_at_start_up() -> None:
    with pytest.raises(ValidationError, match="jwt_secret"):
        Settings(database_url="sqlite://", jwt_secret="short")


def test_a_short_librarian_password_is_refused_at_start_up() -> None:
    with pytest.raises(ValidationError, match="at least 8 characters"):
        Settings(jwt_secret=SECRET, librarian_password="short")


def test_the_librarian_is_created_at_start_up_once(
    database_url: str, session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    settings = Settings(
        database_url=database_url, jwt_secret=SECRET, librarian_password="first password"
    )
    with caplog.at_level(logging.WARNING, logger="library_api"):
        create_app(settings).state.engine.dispose()
    assert caplog.messages == ["Created the librarian 'librarian'."]
    again = settings.model_copy(update={"librarian_password": "another password"})
    create_app(again).state.engine.dispose()
    users = session.scalars(select(User)).all()
    assert [user.username for user in users] == ["librarian"]
    assert verify_password("first password", users[0].password_hash)  # kept, not replaced


def test_with_an_empty_password_no_librarian_is_created(
    database_url: str, session: Session
) -> None:
    create_app(Settings(database_url=database_url, jwt_secret=SECRET)).state.engine.dispose()
    assert session.scalars(select(User)).all() == []


def test_settings_are_read_from_a_env_file_in_the_working_folder(tmp_path: Path) -> None:
    lines = [f"JWT_SECRET={SECRET}", "LIBRARIAN_PASSWORD=from the file", "TOKEN_MINUTES=5"]
    (tmp_path / ".env").write_text("\n".join(lines) + "\n", encoding="utf-8")
    settings = Settings()
    assert (settings.jwt_secret, settings.librarian_password) == (SECRET, "from the file")
    assert settings.token_minutes == 5


def test_environment_variables_win_over_the_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lines = [f"JWT_SECRET={SECRET}", "TOKEN_MINUTES=5"]
    (tmp_path / ".env").write_text("\n".join(lines) + "\n", encoding="utf-8")
    monkeypatch.setenv("TOKEN_MINUTES", "7")
    assert Settings().token_minutes == 7


def test_the_example_secret_matches_env_example() -> None:
    env_example = Path(__file__).resolve().parent.parent / ".env.example"
    assert f"JWT_SECRET={EXAMPLE_JWT_SECRET}\n" in env_example.read_text(encoding="utf-8")


def test_a_warning_is_logged_when_the_example_secret_is_used(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    url = f"sqlite:///{tmp_path / 'library.db'}"
    with caplog.at_level(logging.WARNING, logger="library_api"):
        create_app(Settings(database_url=url, jwt_secret=EXAMPLE_JWT_SECRET)).state.engine.dispose()
    assert caplog.messages == [EXAMPLE_SECRET_WARNING]


def test_no_warning_with_a_secret_of_your_own(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    url = f"sqlite:///{tmp_path / 'library.db'}"
    with caplog.at_level(logging.WARNING, logger="library_api"):
        create_app(Settings(database_url=url, jwt_secret=SECRET)).state.engine.dispose()
    assert caplog.messages == []
