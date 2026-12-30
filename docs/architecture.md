# Maestro architecture

```
Requirement document -> text extraction -> Cortex COMPLETE (structured JSON + confidence) -> user confirms
Business question -> Cortex Search (BUSINESS, TECHNICAL) -> Cortex COMPLETE rewrite -> Cortex Analyst
   -> optimize (sqlglot) -> validate (SELECT only, allow-listed schema, LIMIT) -> EXPLAIN -> execute
   -> answer + sources -> Streamlit
Low confidence, NEEDS_CLARIFICATION, validation failure or negative rating -> REVIEW_QUEUE
```

| Module | Role | FR |
|---|---|---|
| `maestro/chunking.py` | headings-aware chunks with overlap and table names | 2.2 |
| `maestro/ingest.py` | load `KB_CHUNKS`, replace chunks per file | 2.4 |
| `maestro/snowflake_io.py` | Cortex Search and COMPLETE wrappers | 3.1, 3.2 |
| `maestro/prompts.py` | rewrite and parse prompts, confidence flags | 1.3, 1.5, 3.2 |
| `maestro/analyst.py` | Cortex Analyst client, transport injected | 4 |
| `maestro/sql_optimizer.py` | CTE extraction, safe rewrites, diff | 5.1, 5.2 |
| `maestro/sql_validator.py` | read-only, allow-list, row limit | 5.3 |
| `maestro/pipeline.py` | question to result, statuses, step log | 3, 5, 8 |
| `maestro/store.py` | requests, review queue, approved queries | 7, 8 |
| `maestro/report.py` | parse flow, report definition, pipeline skeleton | 1, 6 |
| `eval/` | 26 questions, three modes, scoring | EV |

Design choices
- Every Snowflake call goes through a `Runner`, so the pipeline is unit-tested with a fake.
- Evaluation modes: A has no RAG, B adds the rewrite, C adds approved examples to the knowledge base. The semantic model contains no business definitions, so only retrieval can supply them.
- At most one LLM call per question (rewrite). Parsing a document uses one more call. The cap is 3 (`Config.max_llm_calls`).
- Optimization falls back to the original SQL if sqlglot cannot rewrite it.
