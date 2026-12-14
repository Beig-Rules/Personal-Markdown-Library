"""Tolerant Markdown parsing: frontmatter, headings/sections, links.

Broken or unknown metadata never loses a document: problems are
returned as warnings and parsing continues with what is readable.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

try:
    import yaml

    _YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
except Exception:  # pragma: no cover - PyYAML is a pinned dependency
    yaml = None
    _YAML_LOADER = None

_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*\r?\n?", re.S)
_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$", re.M)
# Bounded + no nested '[': unbounded versions backtrack for minutes on
# a crafted document full of '[' during scan (audit finding).
_MD_LINK_RE = re.compile(r"!?\[[^\]\[]{0,500}\]\(([^)\s(\[]{1,1000})(?:\s+\"[^\"]{0,500}\")?\)")
_WIKI_LINK_RE = re.compile(r"\[\[([^\]|#\[]{1,500})(?:#[^\]|\[]{0,500})?(?:\|[^\]\[]{0,500})?\]\]")
# Frontmatter larger than this is not metadata; parsing it (and YAML
# alias expansion inside it) is a memory/CPU hazard on untrusted files.
MAX_FRONTMATTER_CHARS = 64 * 1024
_CODE_FENCE_RE = re.compile(r"^```.*?^```", re.M | re.S)

KNOWN_FIELDS = {
    "id", "title", "type", "domain", "category", "status", "language",
    "tags", "tools", "aliases", "intents", "tasks", "platforms",
    "project", "purpose", "related", "sources", "summary", "created", "updated",
}
LIST_FIELDS = {"tags", "tools", "aliases", "intents", "tasks", "platforms", "related", "sources"}


@dataclass
class Section:
    heading: str
    heading_path: str
    level: int
    start_offset: int
    end_offset: int
    text: str

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


@dataclass
class ParsedDocument:
    title: str
    frontmatter: dict = field(default_factory=dict)
    frontmatter_id: str | None = None
    body: str = ""
    sections: list[Section] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _safe_str(value, limit: int = 2000) -> str:
    """str() that cannot explode on YAML alias bombs: nested structures
    are counted iteratively with a node budget instead of being
    stringified (a 700-byte alias bomb expands to >300MB of text)."""
    if isinstance(value, (str, int, float, bool)):
        return str(value)[:limit]
    budget = [200]
    parts: list[str] = []

    def walk(v, depth: int) -> None:
        if budget[0] <= 0 or depth > 6:
            return
        budget[0] -= 1
        if isinstance(v, dict):
            for kk, vv in list(v.items())[:20]:
                parts.append(str(kk)[:100])
                walk(vv, depth + 1)
        elif isinstance(v, (list, tuple)):
            for item in list(v)[:20]:
                walk(item, depth + 1)
        elif v is not None:
            parts.append(str(v)[:200])

    walk(value, 0)
    return " ".join(parts)[:limit]


def _coerce_metadata(raw: dict, warnings: list[str]) -> dict:
    meta: dict = {}
    for key, value in list(raw.items())[:200]:
        k = str(key).strip().lower()[:100]
        if k in LIST_FIELDS:
            if isinstance(value, list):
                meta[k] = [_safe_str(v, 500).strip() for v in value[:100]
                           if _safe_str(v, 500).strip()]
            elif value is None:
                meta[k] = []
            else:
                meta[k] = [_safe_str(value, 500).strip()]
        elif isinstance(value, (str, int, float, bool)):
            meta[k] = str(value).strip()[:2000]
        elif value is not None:
            # Unknown complex values are kept as text, never fatal.
            meta[k] = _safe_str(value)
    return meta


def parse_document(text: str, filename: str) -> ParsedDocument:
    warnings: list[str] = []
    body = text
    frontmatter: dict = {}
    m = _FRONTMATTER_RE.match(text)
    if m:
        body = text[m.end():]
        if yaml is None:
            warnings.append("frontmatter_not_parsed_no_yaml")
        elif len(m.group(1)) > MAX_FRONTMATTER_CHARS:
            warnings.append("frontmatter_too_large_not_parsed")
        else:
            try:
                loaded = yaml.load(m.group(1), Loader=_YAML_LOADER)
                if isinstance(loaded, dict):
                    frontmatter = _coerce_metadata(loaded, warnings)
                elif loaded is not None:
                    warnings.append("frontmatter_not_a_mapping")
            except Exception:
                warnings.append("frontmatter_yaml_error")

    # Sections split by headings; code fences excluded from heading scan.
    scan = _CODE_FENCE_RE.sub(lambda mm: "\n" * mm.group(0).count("\n"), body)
    headings = [(mm.start(), len(mm.group(1)), mm.group(2).strip())
                for mm in _HEADING_RE.finditer(scan)]
    sections: list[Section] = []
    stack: list[tuple[int, str]] = []
    if not headings or headings[0][0] > 0:
        intro_end = headings[0][0] if headings else len(body)
        intro = body[:intro_end].strip()
        if intro:
            sections.append(Section("", "", 0, 0, intro_end, intro))
    for i, (pos, level, heading) in enumerate(headings):
        end = headings[i + 1][0] if i + 1 < len(headings) else len(body)
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, heading))
        path = " > ".join(h for _, h in stack)
        sections.append(Section(heading, path, level, pos, end, body[pos:end].strip()))
    if not sections:
        sections.append(Section("", "", 0, 0, len(body), body.strip()))

    title = frontmatter.get("title") or ""
    if not title:
        for level, heading in [(s.level, s.heading) for s in sections]:
            if level == 1 and heading:
                title = heading
                break
    if not title:
        title = re.sub(r"\.(md|markdown|mdx)$", "", filename, flags=re.I).replace("-", " ").replace("_", " ")

    links: list[str] = []
    for target in _MD_LINK_RE.findall(body):
        t = target.strip().strip("<>")
        if t and not re.match(r"^(https?|mailto|ftp):", t, re.I) and not t.startswith("#"):
            links.append(t.split("#")[0])
    for target in _WIKI_LINK_RE.findall(body):
        t = target.strip()
        if t:
            links.append(t if re.search(r"\.(md|markdown|mdx)$", t, re.I) else t + ".md")

    fm_id = frontmatter.get("id") or None
    return ParsedDocument(
        title=title, frontmatter=frontmatter, frontmatter_id=fm_id,
        body=body, sections=sections, links=links, warnings=warnings,
    )
