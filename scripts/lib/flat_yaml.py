"""Minimal parser for the flat metadata format (see templates/metadata.yml).

One `key: value` per line; values may be quoted strings, numbers, null, or
JSON-style inline arrays. Comments and indented lines are ignored.

A quoted string or array that cannot be read whole (for example an unescaped
quote inside it) raises FlatYamlError: dropping part of a value would lose data
without anyone noticing.
"""

from __future__ import annotations

import json
import re

# `.` must not match line terminators, so a key line ending in "\r" is skipped
# the same way everywhere.
_LINE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*):\s*([^\r\n  ]*)")
_NUMBER = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
_COMMENT = re.compile(r"\s+#[^\r\n  ]*$")
_FRONT_MATTER = re.compile(r"^---\r?\n([\s\S]*?)\r?\n---")


class FlatYamlError(ValueError):
    pass


def parse_flat_yaml(text: str, source: str | None = None, first_line: int = 1) -> dict:
    """`source` and `first_line` say where `text` comes from, for error messages."""
    out: dict = {}
    for number, line in enumerate(text.split("\n"), first_line):
        m = _LINE.fullmatch(line)
        if m:
            try:
                out[m.group(1)] = _parse_value(m.group(2))
            except ValueError as error:
                where = f"{source}:{number}" if source else f"line {number}"
                raise FlatYamlError(f'{where}: "{m.group(1)}": {error}') from error
    return out


def _parse_value(value: str):
    raw = value.strip()
    if raw.startswith('"'):
        end = _closing_quote(raw)
        if end < 0:
            raise ValueError("no closing quote")
        _only_comment(raw[end + 1 :], "closing quote")
        return json.loads(raw[: end + 1])
    # Before comments are stripped: " #" may be part of an item.
    if raw.startswith("["):
        return _parse_array(raw)
    raw = _COMMENT.sub("", raw).strip()
    if raw in ("", "null", "~"):
        return None
    if _NUMBER.fullmatch(raw):
        number = float(raw)
        return int(number) if number.is_integer() else number
    if raw.startswith("'"):
        raw = raw[1:]
    if raw.endswith("'"):
        raw = raw[:-1]
    return raw


def _parse_array(raw: str):
    # The second candidate reads the older single-quoted form: ['a', 'b'].
    for candidate in (raw, raw.replace("'", '"')):
        try:
            value, end = json.JSONDecoder().raw_decode(candidate)
        except ValueError:
            continue
        _only_comment(raw[end:], "closing bracket")
        return value
    raise ValueError('invalid list: write a JSON array on one line and escape quotes inside an item as \\"')


def _only_comment(rest: str, after: str) -> None:
    if rest and not re.match(r"\s+#", rest):
        raise ValueError(f'text after the {after}: {rest.strip()[:40]!r} (escape quotes inside a string as \\")')


def _closing_quote(raw: str) -> int:
    i = 1
    while i < len(raw):
        if raw[i] == "\\":
            i += 1
        elif raw[i] == '"':
            return i
        i += 1
    return -1


def parse_front_matter(text: str, source: str | None = None) -> dict:
    """Reads the `---` front matter block of a Markdown file, or {} if none."""
    m = _FRONT_MATTER.match(text)
    return parse_flat_yaml(m.group(1), source, first_line=2) if m else {}
