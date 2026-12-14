"""Persian/Arabic/English text normalization for search.

Normalization is applied symmetrically at index time and query time.
Original document text is never modified.
"""
from __future__ import annotations

import re
import unicodedata

_CHAR_MAP = {
    "ي": "ی",  # Arabic yeh -> Persian yeh
    "ك": "ک",  # Arabic kaf -> Persian kaf
    "ة": "ه",  # teh marbuta -> heh (index/query only)
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ؤ": "و", "ئ": "ی", "ى": "ی",
    "ۀ": "ه",  # heh with yeh above (U+06C0) -> heh
}
# Arabic diacritics (harakat, tanwin, shadda, sukun), superscript alef,
# Quranic marks, and tatweel/kashida.
_DIACRITICS = re.compile(
    "[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06dc\u06df-\u06e4"
    "\u06e7\u06e8\u06ea-\u06ed\u0640]"
)
_DIGITS = {}
for i in range(10):
    _DIGITS[chr(0x06F0 + i)] = str(i)  # Persian digits ۰-۹
    _DIGITS[chr(0x0660 + i)] = str(i)  # Arabic-Indic digits ٠-٩

ZWNJ = "\u200c"
_TOKEN_RE = re.compile(r"[0-9a-zA-Z\u0600-\u06ff]+")
_CAMEL_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


_TRANSLATE = {ord(k): v for k, v in {**_CHAR_MAP, **_DIGITS}.items()}
_WS_RE = re.compile(r"\s+")


def base_normalize(text: str) -> str:
    """Canonical form: mapped letters, no diacritics, Latin digits,
    ZWNJ becomes a space, lowercased, whitespace collapsed."""
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text).translate(_TRANSLATE)
    text = _DIACRITICS.sub("", text)
    text = text.replace(ZWNJ, " ").replace("\u200d", "")
    return _WS_RE.sub(" ", text.lower()).strip()


def _split_code_word(word: str) -> list[str]:
    parts: list[str] = []
    for chunk in re.split(r"[_\-\s]+", word):
        if not chunk:
            continue
        parts.extend(p for p in _CAMEL_RE.split(chunk) if p)
    return parts


def expand_tokens(text: str) -> list[str]:
    """Tokens for indexing/querying, including joined ZWNJ forms and
    camelCase/snake_case parts, so partial and compound forms match."""
    tokens: list[str] = []
    seen: set[str] = set()

    def add(tok: str) -> None:
        if tok and tok not in seen:
            seen.add(tok)
            tokens.append(tok)

    for raw in re.split(r"\s+", text or ""):
        if not raw:
            continue
        if ZWNJ in raw:
            add(base_normalize(raw.replace(ZWNJ, "")))   # joined form
        # Code-word parts only differ from plain tokens when the raw word
        # contains a separator or a camelCase boundary.
        if "_" in raw or "-" in raw or _CAMEL_RE.search(raw):
            for part in _split_code_word(raw):
                add(base_normalize(part))
    for tok in _TOKEN_RE.findall(base_normalize(text)):
        add(tok)
    return tokens


def index_text(text: str) -> str:
    """Text stored in FTS: base-normalized text plus expanded tokens."""
    base = base_normalize(text)
    extra = " ".join(expand_tokens(text))
    return (base + " " + extra).strip()


def query_tokens(query: str) -> list[str]:
    return _TOKEN_RE.findall(base_normalize(query))


def detect_language(text: str) -> str:
    fa = len(re.findall(r"[\u0600-\u06ff]", text or ""))
    en = len(re.findall(r"[A-Za-z]", text or ""))
    if fa == 0 and en == 0:
        return "unknown"
    if fa and en and min(fa, en) / max(fa, en) > 0.25:
        return "mixed"
    return "fa" if fa >= en else "en"
