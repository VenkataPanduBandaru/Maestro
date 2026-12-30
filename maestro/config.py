"""Central configuration. Values can be overridden with MAESTRO_* environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    return os.environ.get(f"MAESTRO_{name}", default)


@dataclass(frozen=True)
class Config:
    database: str = field(default_factory=lambda: _env("DATABASE", "DEVDIGITALDB"))
    schema: str = field(default_factory=lambda: _env("SCHEMA", "MAESTRO"))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "mistral-large2"))
    top_k: int = int(_env("TOP_K", "4"))
    min_relevance: float = float(_env("MIN_RELEVANCE", "0.0"))
    confidence_threshold: float = float(_env("CONFIDENCE_THRESHOLD", "0.7"))
    row_limit: int = int(_env("ROW_LIMIT", "1000"))
    max_llm_calls: int = 3  # NFR-4
    chunk_tokens: int = 400
    chunk_overlap_tokens: int = 50

    @property
    def fq_schema(self) -> str:
        return f"{self.database}.{self.schema}"

    def fq(self, obj: str) -> str:
        return f"{self.fq_schema}.{obj}"

    @property
    def allowed_schemas(self) -> frozenset[str]:
        """Schemas generated SQL may read from (FR-5.3)."""
        return frozenset({self.fq_schema.upper()})
