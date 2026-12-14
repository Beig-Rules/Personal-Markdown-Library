"""Minimal sanitized Markdown -> HTML renderer for preview.

All raw HTML is escaped. Remote images are blocked (offline/privacy);
local images are rewritten to the restricted asset endpoint.
"""
from __future__ import annotations

import html
import re
from urllib.parse import quote


# Bounded quantifiers everywhere: an unbounded [^\]]+ on a line of
# 50k '[' characters backtracks quadratically (measured 79s) and would
# hang preview of a crafted document.
_IMG_RE = re.compile(r"!\[([^\]\[]{0,500})\]\(([^)\s\[]{1,1000})\)")
_LINK_RE = re.compile(r"\[([^\]\[]{1,500})\]\(([^)\s\[]{1,1000})\)")
_WIKI_RE = re.compile(r"\[\[([^\]|\[]{1,500})(?:\|([^\]\[]{1,500}))?\]\]")
_CODE_RE = re.compile(r"`([^`]{1,2000})`")
_BOLD_RE = re.compile(r"\*\*([^*]{1,2000})\*\*")
_EM_RE = re.compile(r"(?<!\*)\*([^\*\n]{1,2000})\*(?!\*)")
_LANG_RE = re.compile(r"[\w+#.-]{1,30}")


def _inline(text: str, doc_id: str) -> str:
    text = html.escape(text)

    def img(m: re.Match) -> str:
        alt, src = m.group(1), html.unescape(m.group(2))
        if re.match(r"^(https?:)?//", src, re.I) or src.lower().startswith("data:"):
            return f'<span class="remote-img" title="remote image blocked">🖼 {alt} (remote image blocked)</span>'
        return f'<img alt="{alt}" src="/api/v1/documents/{quote(doc_id, safe="")}/asset?path={quote(src)}">'

    text = _IMG_RE.sub(img, text)

    def link(m: re.Match) -> str:
        label, href = m.group(1), html.unescape(m.group(2))
        if re.match(r"^(javascript|data|vbscript):", href, re.I):
            return label
        if re.match(r"^https?://", href, re.I):
            return f'<a href="{html.escape(href, quote=True)}" target="_blank" rel="noopener noreferrer">{label}</a>'
        return f'<a href="#" data-local-link="{html.escape(href, quote=True)}">{label}</a>'

    text = _LINK_RE.sub(link, text)
    text = _WIKI_RE.sub(
        lambda m: f'<a href="#" data-local-link="{html.escape(m.group(1), quote=True)}">{m.group(2) or m.group(1)}</a>',
        text)
    text = _CODE_RE.sub(r"<code>\1</code>", text)
    text = _BOLD_RE.sub(r"<strong>\1</strong>", text)
    text = _EM_RE.sub(r"<em>\1</em>", text)
    return text


def render_markdown(body: str, doc_id: str) -> str:
    lines = body.splitlines()
    out: list[str] = []
    i = 0
    in_list: str | None = None

    def close_list():
        nonlocal in_list
        if in_list:
            out.append(f"</{in_list}>")
            in_list = None

    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            close_list()
            fence_info = line.strip()[3:].strip()
            raw_lang = fence_info.split()[0] if fence_info else ""
            # Whitelist the language token: html.escape alone does not
            # stop attribute breakout via spaces/'=' — a fence like
            # ```x onmouseover=alert(1) was stored XSS in preview.
            lang = raw_lang if _LANG_RE.fullmatch(raw_lang) else "text"
            buf = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i]); i += 1
            i += 1
            out.append(f'<pre><code class="language-{lang}">{html.escape(chr(10).join(buf))}</code></pre>')
            continue
        m = re.match(r"^(#{1,6})[ \t]+(.+)$", line)
        if m:
            close_list()
            level = len(m.group(1))
            out.append(f"<h{level}>{_inline(m.group(2).strip(), doc_id)}</h{level}>")
            i += 1
            continue
        if re.match(r"^\s*([-*_])(\s*\1){2,}\s*$", line):
            close_list(); out.append("<hr>"); i += 1; continue
        if line.strip().startswith(">"):
            close_list()
            out.append(f"<blockquote>{_inline(line.strip().lstrip('>').strip(), doc_id)}</blockquote>")
            i += 1; continue
        m = re.match(r"^\s*[-*+][ \t]+(.+)$", line)
        if m:
            if in_list != "ul":
                close_list(); out.append("<ul>"); in_list = "ul"
            out.append(f"<li>{_inline(m.group(1), doc_id)}</li>"); i += 1; continue
        m = re.match(r"^\s*\d+[.)][ \t]+(.+)$", line)
        if m:
            if in_list != "ol":
                close_list(); out.append("<ol>"); in_list = "ol"
            out.append(f"<li>{_inline(m.group(1), doc_id)}</li>"); i += 1; continue
        if "|" in line and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1]):
            close_list()
            head = [c.strip() for c in line.strip().strip("|").split("|")]
            out.append("<table><thead><tr>" + "".join(
                f"<th>{_inline(c, doc_id)}</th>" for c in head) + "</tr></thead><tbody>")
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                out.append("<tr>" + "".join(f"<td>{_inline(c, doc_id)}</td>" for c in cells) + "</tr>")
                i += 1
            out.append("</tbody></table>")
            continue
        if not line.strip():
            close_list(); i += 1; continue
        close_list()
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,6})[ \t]", lines[i]) \
                and not lines[i].strip().startswith("```"):
            para.append(lines[i].strip()); i += 1
        out.append(f"<p>{_inline(' '.join(para), doc_id)}</p>")
    close_list()
    return "\n".join(out)
