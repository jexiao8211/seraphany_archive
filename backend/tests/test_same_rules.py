"""The website repeats a few rules so that it can answer at once. They must stay the same."""

import re
from pathlib import Path

import pytest

from app.places import US_STATES
from app.schemas import MAX_IMAGES, Password
from app.storage import MAX_FILE_SIZE

CONSTANTS = Path(__file__).parents[2] / "frontend/src/config/constants.ts"


def on_website(name: str) -> str:
    match = re.search(rf"export const {name} =\s+(.+)", CONSTANTS.read_text("utf-8"))
    assert match
    return match[1]


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MAX_FILE_SIZE_MB", MAX_FILE_SIZE / 1024 / 1024),
        ("MAX_IMAGES_PER_PRODUCT", MAX_IMAGES),
        ("MIN_PASSWORD_LENGTH", Password.__metadata__[0].metadata[0].min_length),
    ],
)
def test_limits(name, value):
    assert int(on_website(name)) == value


def test_us_states():
    assert set(re.findall(r"\b[A-Z]{2}\b", on_website("US_STATES"))) == US_STATES
