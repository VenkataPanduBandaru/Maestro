"""FR-2: load sample documents into KB_CHUNKS.

Usage: python -m maestro.ingest [--with-examples] [--docs data/docs]
Re-ingesting a file replaces its old chunks (FR-2.4). The approved-example document is loaded
only with --with-examples, so evaluation modes A and B do not see it (mode C does).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .chunking import Chunk, chunk_document
from .config import Config
from .documents import extract_text
from .snowflake_io import Runner

KNOWN_TABLES = ["SAMPLE_CUSTOMERS", "SAMPLE_ACCOUNTS", "SAMPLE_TRANSACTIONS", "SAMPLE_PRODUCTS"]
EXAMPLES_FILE = "approved_examples.md"


def collect(docs_dir: Path, cfg: Config, with_examples: bool) -> list[Chunk]:
    out: list[Chunk] = []
    for collection in ("business", "technical"):
        for path in sorted((docs_dir / collection).glob("*.md")):
            if path.name == EXAMPLES_FILE and not with_examples:
                continue
            text = extract_text(path.read_bytes(), path.name)
            out += chunk_document(text, path.name, collection.upper(), KNOWN_TABLES,
                                  cfg.chunk_tokens, cfg.chunk_overlap_tokens)
    return out


def load(runner: Runner, cfg: Config, chunks: list[Chunk]) -> None:
    for name in {c.source_file for c in chunks} | {EXAMPLES_FILE}:
        runner.run(f"DELETE FROM {cfg.fq('KB_CHUNKS')} WHERE SOURCE_FILE = %s", (name,))
    for c in chunks:
        runner.run(
            f"INSERT INTO {cfg.fq('KB_CHUNKS')} (TEXT, SOURCE_FILE, COLLECTION, SECTION_TITLE, TABLE_NAMES) "
            "VALUES (%s, %s, %s, %s, %s)",
            (c.text, c.source_file, c.collection, c.section_title, ",".join(c.table_names)),
        )


def main() -> None:
    from .connect import local_runner

    p = argparse.ArgumentParser()
    p.add_argument("--docs", default="data/docs")
    p.add_argument("--with-examples", action="store_true")
    args = p.parse_args()
    cfg = Config()
    chunks = collect(Path(args.docs), cfg, args.with_examples)
    load(local_runner(), cfg, chunks)
    print(f"loaded {len(chunks)} chunks")


if __name__ == "__main__":
    main()
