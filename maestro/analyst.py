"""FR-4: Cortex Analyst client. The HTTP transport is injected.

In Streamlit in Snowflake pass a `post` built on `_snowflake.send_snow_api_request`.
Locally pass a function that POSTs to `https://<account>.snowflakecomputing.com` with the
connection's session token. UNVERIFIED against a live account.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

ANALYST_PATH = "/api/v2/cortex/analyst/message"


@dataclass(frozen=True)
class AnalystAnswer:
    sql: str | None
    interpretation: str
    suggestions: tuple[str, ...]


def ask_analyst(post: Callable[[str, dict], dict], semantic_model_file: str, question: str) -> AnalystAnswer:
    body = {
        "messages": [{"role": "user", "content": [{"type": "text", "text": question}]}],
        "semantic_model_file": semantic_model_file,  # e.g. "@DB.SCHEMA.STAGE/model.yaml"
    }
    reply = post(ANALYST_PATH, body)
    sql, text, suggestions = None, "", []
    for item in reply.get("message", {}).get("content", []):
        kind = item.get("type")
        if kind == "sql":
            sql = item.get("statement")
        elif kind == "text":
            text += item.get("text", "")
        elif kind == "suggestions":
            suggestions.extend(item.get("suggestions", []))
    return AnalystAnswer(sql, text, tuple(suggestions))
