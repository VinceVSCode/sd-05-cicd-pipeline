"""The package imports and has a version."""

from __future__ import annotations

import library_api


def test_package_has_a_version() -> None:
    assert library_api.__version__ == "0.1.0"
