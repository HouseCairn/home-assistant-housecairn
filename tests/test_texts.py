"""How much the texts shown to people say: the wording rules of HouseCairn, as on the web.

A screen says the action and the state; an error says what happened, then what to do. The
detail is in the README and the guide. The web application checks the same rules on its
catalogs (`tests/test_design_length.py` of HouseCairn/housecairn).
"""

from __future__ import annotations

import json
import pathlib
import re
from collections.abc import Iterator
from typing import Any

import pytest
import yaml

ROOT = pathlib.Path(__file__).parents[1]
COMPONENT = ROOT / "custom_components" / "housecairn"
STRINGS = COMPONENT / "strings.json"
LANGUAGES = {
    "en": COMPONENT / "translations" / "en.json",
    "fr": COMPONENT / "translations" / "fr.json",
}
BLUEPRINTS = sorted((ROOT / "blueprints" / "automation" / "housecairn").glob("*.yaml"))

# No text says more than this. A text that must, legal or security, is listed with its reason.
MAX_WORDS = 25
LONG_ALLOWED: dict[str, str] = {}
# The help under a field, and the description of a field of an action.
MAX_FIELD_WORDS = 12
# The French says at most 20 % more, from ten English words on.
FRENCH_RATIO = 1.2
FRENCH_FROM = 10

PLACEHOLDER = re.compile(r"\{[a-z_]+\}")
LINK_TARGET = re.compile(r"\]\([^)]*\)")


def _texts(node: Any, path: str = "") -> Iterator[tuple[str, str]]:
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _texts(value, f"{path}.{key}" if path else key)
    else:
        yield path, node


def _load(path: pathlib.Path) -> dict[str, str]:
    return dict(_texts(json.loads(path.read_text(encoding="utf-8"))))


def _words(text: str) -> int:
    """Words, not the French spaced punctuation (` ;`, ` :`) nor the target of a link."""
    return sum(1 for word in LINK_TARGET.sub("]", text).split() if any(c.isalnum() for c in word))


def _is_field_help(key: str) -> bool:
    return ".data_description." in key or (".fields." in key and key.endswith(".description"))


ENGLISH = _load(STRINGS)
FRENCH = _load(LANGUAGES["fr"])


def test_the_english_translation_is_strings_json() -> None:
    assert _load(LANGUAGES["en"]) == ENGLISH


def test_french_has_the_keys_and_placeholders_of_english() -> None:
    assert FRENCH.keys() == ENGLISH.keys()
    for key, text in ENGLISH.items():
        assert set(PLACEHOLDER.findall(FRENCH[key])) == set(PLACEHOLDER.findall(text)), key


@pytest.mark.parametrize("language", ["en", "fr"])
def test_no_text_is_too_long(language: str) -> None:
    texts = ENGLISH if language == "en" else FRENCH
    too_long = {
        key: _words(text)
        for key, text in texts.items()
        if _words(text) > MAX_WORDS and key not in LONG_ALLOWED
    }
    assert too_long == {}


@pytest.mark.parametrize("language", ["en", "fr"])
def test_field_help_is_short(language: str) -> None:
    texts = ENGLISH if language == "en" else FRENCH
    too_long = {
        key: _words(text)
        for key, text in texts.items()
        if _is_field_help(key) and _words(text) > MAX_FIELD_WORDS
    }
    assert too_long == {}


def test_french_is_not_much_longer() -> None:
    too_long = {
        key: (_words(text), _words(FRENCH[key]))
        for key, text in ENGLISH.items()
        if _words(text) >= FRENCH_FROM and _words(FRENCH[key]) > FRENCH_RATIO * _words(text)
    }
    assert too_long == {}


def test_the_name_shown_is_housecairn() -> None:
    for texts in (ENGLISH, FRENCH):
        assert [key for key, text in texts.items() if "Housecairn" in text] == []
    for path in (COMPONENT / "manifest.json", ROOT / "hacs.json"):
        assert json.loads(path.read_text(encoding="utf-8"))["name"] == "HouseCairn"


class _BlueprintLoader(yaml.SafeLoader):
    """Reads `!input` as a plain string: only the texts are looked at here."""


_BlueprintLoader.add_constructor("!input", lambda loader, node: loader.construct_scalar(node))


@pytest.mark.parametrize("path", BLUEPRINTS, ids=lambda path: path.name)
def test_blueprint_texts(path: pathlib.Path) -> None:
    blueprint = yaml.load(path.read_text(encoding="utf-8"), Loader=_BlueprintLoader)["blueprint"]  # noqa: S506
    assert "Housecairn" not in path.read_text(encoding="utf-8")
    assert _words(blueprint["description"]) <= MAX_WORDS
    for name, field in blueprint["input"].items():
        assert _words(field["description"]) <= MAX_FIELD_WORDS, name
