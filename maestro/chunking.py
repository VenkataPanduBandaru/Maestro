"""FR-2.2: split documents into overlapping chunks with metadata."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_TOKENS_PER_WORD = 1.3  # rough estimate; avoids a tokenizer dependency


@dataclass(frozen=True)
class Chunk:
    text: str
    source_file: str
    collection: str
    section_title: str
    table_names: tuple[str, ...] = field(default_factory=tuple)


def _words_for(tokens: int) -> int:
    return max(1, int(tokens / _TOKENS_PER_WORD))


def _sections(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, list[str]]] = [("", [])]
    for line in text.splitlines():
        m = _HEADING.match(line)
        if m:
            out.append((m.group(2).strip(), []))
        else:
            out[-1][1].append(line)
    return [(t, "\n".join(ls).strip()) for t, ls in out if "\n".join(ls).strip()]


def find_tables(text: str, known_tables: list[str]) -> tuple[str, ...]:
    upper = text.upper()
    return tuple(t for t in known_tables if re.search(rf"\b{re.escape(t.upper())}\b", upper))


def chunk_document(
    text: str,
    source_file: str,
    collection: str,
    known_tables: list[str] | None = None,
    chunk_tokens: int = 400,
    overlap_tokens: int = 50,
) -> list[Chunk]:
    size, overlap = _words_for(chunk_tokens), _words_for(overlap_tokens)
    if overlap >= size:
        raise ValueError("overlap must be smaller than chunk size")
    known = known_tables or []
    chunks: list[Chunk] = []
    for title, body in _sections(text):
        words = body.split()
        start = 0
        while start < len(words):
            piece = " ".join(words[start : start + size])
            chunks.append(Chunk(piece, source_file, collection, title, find_tables(piece, known)))
            if start + size >= len(words):
                break
            start += size - overlap
    return chunks
