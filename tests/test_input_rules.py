"""Input that once gave a 500 error or a wrong answer in SD-02 (its version 1.0.1)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import add_book
from library_api.schemas import MAX_ID, normalise_isbn

TOO_BIG = MAX_ID + 1  # 2147483648: more than a 32-bit integer holds


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", f"/books/{TOO_BIG}", None),
        ("GET", "/books/99999999999999999999", None),
        ("PATCH", f"/books/{TOO_BIG}", {"title": "T"}),
        ("DELETE", f"/books/{TOO_BIG}", None),
        ("GET", f"/books?offset={TOO_BIG}", None),
        ("GET", "/books?offset=10000000000000000000", None),
    ],
)
def test_numbers_too_large_for_the_database_are_refused_with_422(
    client: TestClient, auth: dict[str, str], method: str, path: str, body: dict[str, Any] | None
) -> None:
    answer = client.request(method, path, json=body, headers=auth)
    assert answer.status_code == 422, answer.text


@pytest.mark.parametrize("path", ["/books/0", "/books/-1"])
def test_ids_below_1_are_refused_with_422(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 422


def test_the_largest_id_is_still_accepted(client: TestClient) -> None:
    assert client.get(f"/books/{MAX_ID}").status_code == 404
    assert client.get(f"/books?offset={MAX_ID}").json()["items"] == []


# Each control character sits inside the text: at the ends it is trimmed like a space.
@pytest.mark.parametrize(
    "bad", ["a\u0000b", "tab\there", "line\nbreak", "bell\u0007ring", "c1\u0085x"]
)
def test_text_with_a_control_character_is_refused_with_422(
    client: TestClient, auth: dict[str, str], bad: str
) -> None:
    book = {"isbn": "9780306406157", "title": bad, "author": "A"}
    assert client.post("/books", json=book, headers=auth).status_code == 422
    assert client.get("/books", params={"q": bad}).status_code == 422


def test_a_search_longer_than_200_characters_is_refused(client: TestClient) -> None:
    assert client.get("/books", params={"q": "a" * 201}).status_code == 422


def test_a_username_with_a_nul_is_refused_like_a_wrong_password(client: TestClient) -> None:
    answer = client.post("/auth/token", data={"username": "libr\u0000arian", "password": "x"})
    assert answer.status_code == 401
    assert answer.json()["detail"] == "Wrong username or password"


def test_greek_and_other_letters_are_accepted(client: TestClient, auth: dict[str, str]) -> None:
    book = add_book(client, auth, title="Οδύσσεια", author="Όμηρος")
    assert book["title"] == "Οδύσσεια"
    # Same letter case: SQLite ignores case only for English letters.
    found = client.get("/books", params={"q": "δύσσ"}).json()["items"]
    assert [item["id"] for item in found] == [book["id"]]


@pytest.mark.parametrize("digits", ["٩٧٨٠٣٠٦٤٠٦١٥٧", "٠٣٠٦٤٠٦١٥٢", "９７８０３０６４０６１５７"])
def test_an_isbn_must_use_the_digits_0_to_9(digits: str) -> None:
    with pytest.raises(ValueError, match="10 or 13 digits"):
        normalise_isbn(digits)


def test_percent_and_underscore_are_searched_as_plain_text(
    client: TestClient, auth: dict[str, str]
) -> None:
    add_book(client, auth, isbn="9780306406157", title="Dune", author="Frank Herbert")
    add_book(client, auth, isbn="9780804429573", title="100% Python", author="A")
    add_book(client, auth, isbn="9780131103627", title="snake_case", author="B")

    def titles(q: str) -> list[str]:
        return [book["title"] for book in client.get("/books", params={"q": q}).json()["items"]]

    assert titles("%") == ["100% Python"]
    assert titles("_") == ["snake_case"]
    assert titles("0%") == ["100% Python"]
    assert titles("e_c") == ["snake_case"]
    assert titles("D_ne") == []
    assert titles("\\") == []
