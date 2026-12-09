"""Check a running API from outside, the way a visitor would use it.

Usage: python scripts/smoke_test.py [BASE_URL] [--version X.Y.Z]
(BASE_URL defaults to http://localhost:8000)

It logs in as LIBRARIAN_USERNAME with LIBRARIAN_PASSWORD, read from the
environment, then adds, reads and deletes one book. With --version it also
checks that /health reports that version. It never prints the password or the
token. CI runs it against the Docker image, and the deploy job against the
staging deployment. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

SMOKE_TITLE = "Smoke test book"
SMOKE_BOOK: dict[str, object] = {"isbn": "9780000000002", "title": SMOKE_TITLE, "author": "CI"}


def call(
    url: str,
    token: str | None = None,
    form: dict[str, str] | None = None,
    body: dict[str, object] | None = None,
    method: str | None = None,
) -> tuple[int, Any]:
    """Send a request and return the status code and the JSON body (or None).

    It is a GET, or a POST when ``form`` (a login form) or ``body`` (JSON) is given.
    """
    request = urllib.request.Request(url, method=method)
    if form is not None:
        request.data = urllib.parse.urlencode(form).encode()
    elif body is not None:
        request.data = json.dumps(body).encode()
        request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=10) as answer:
            status, raw = answer.status, answer.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    try:
        return status, json.loads(raw) if raw else None
    except ValueError:
        return status, None


def remove_leftovers(base: str, token: str) -> None:
    """Delete the smoke-test book if an earlier, interrupted run left it behind."""
    _, page = call(f"{base}/books?q={urllib.parse.quote(SMOKE_TITLE)}")
    for book in (page or {}).get("items", []):
        call(f"{base}/books/{book['id']}", token=token, method="DELETE")


def run_checks(base: str, username: str, password: str, version: str | None) -> list[bool]:
    """Run every check, print one line for each, and return whether each passed."""
    results = []

    def check(name: str, ok: bool, detail: object) -> None:
        results.append(ok)
        print(f"{'ok  ' if ok else 'FAIL'} {name}: {detail}")

    status, health = call(f"{base}/health")
    check("health", status == 200, status)
    if version is not None:
        reported = (health or {}).get("version")
        check(f"version is {version}", reported == version, reported)
    check("OpenAPI page", call(f"{base}/docs")[0] == 200, "served")
    check("books without a token", call(f"{base}/books")[0] == 200, "readable")
    status, _ = call(f"{base}/books", body=SMOKE_BOOK)
    check("adding a book without a token", status == 401, status)
    status, _ = call(f"{base}/books", token="a.b.c", body=SMOKE_BOOK)
    check("adding a book with a forged token", status == 401, status)

    status, login = call(f"{base}/auth/token", form={"username": username, "password": password})
    check("log in as the librarian", status == 200, status)
    token = (login or {}).get("access_token") if status == 200 else None
    if not token:
        return results
    remove_leftovers(base, token)
    status, book = call(f"{base}/books", token=token, body=SMOKE_BOOK)
    check("add a book", status == 201, status)
    if status == 201:
        book_id = book["id"]
        check("read it back", call(f"{base}/books/{book_id}")[0] == 200, book_id)
        status, _ = call(f"{base}/books/{book_id}", token=token, method="DELETE")
        check("delete it", status == 204, status)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("base_url", nargs="?", default="http://localhost:8000")
    parser.add_argument("--version", help="the version /health must report")
    args = parser.parse_args(argv)
    username = os.environ.get("LIBRARIAN_USERNAME", "librarian")
    password = os.environ.get("LIBRARIAN_PASSWORD", "")
    if not password:
        print("Error: set LIBRARIAN_PASSWORD in the environment.", file=sys.stderr)
        return 2
    results = run_checks(args.base_url.rstrip("/"), username, password, args.version)
    print(f"{sum(results)} of {len(results)} checks passed.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
