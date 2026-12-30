# Maestro: Requirements

Project owner: Venkata Pandu Bandaru (Team Symphony)
Status: requirements for a build session. Nothing in this file is built yet unless marked EXISTING.
Source of truth for the original concept: `C:\Users\Venkata.Bandaru\OneDrive - Entain Group\Documents\Maestro.pptx` (6 slides, mostly images; read the images, the text layer is empty).

## 1. Purpose

Maestro accelerates report-driven pipelines on Snowflake. A business user or analyst supplies a requirement document or a business question. Maestro uses AI to turn it into a report, the SQL behind it, and the pipeline pieces needed, with a developer stepping in only when AI confidence is low.

Problem it removes (from the deck, "Existing approach"):
- Manual coordination between reporting, engineering, operations, QA and BA teams.
- Long time from requirement to dashboard.
- Complex, repetitive ETL and transformations.
- Poor handling of unstructured input (requirement documents).
- Duplicated effort, high maintenance, low adaptability to changed requirements.

Target outcome ("AI-powered Maestro approach"):
- Central request management that reduces coordination overhead.
- Shorter time to dashboard through AI automation and reusable pipelines.
- Less repetitive ETL through generated code and templates.
- Unstructured documents handled by AI pre-processing.
- Adaptive workflow: developer intervention only when AI confidence is low.

## 2. Scope

In scope:
1. Requirement-document intake and AI parsing.
2. **RAG step (new)**: retrieve business and technical documentation, then rewrite the user question into a precise prompt for Cortex Analyst.
3. Text-to-SQL through Snowflake Cortex Analyst with a semantic model.
4. Subquery extraction and SQL optimization.
5. Streamlit app: request submission, report generation, answer display, source citations, developer review queue.
6. Evaluation harness that measures accuracy with and without RAG.
7. Documentation and a short demo script.

Out of scope for this build:
- Production deployment, PROD data access, or any PROD change.
- Replacing the BI reporting tool. Maestro produces the report definition and SQL; connecting to the BI tool is a later phase.
- Training or fine-tuning models.
- Streaming ingestion, Informatica and OpenFlow migration work (separate projects).

## 3. Architecture

Flow (matches the deck's architecture slide, plus the RAG step):

```
Requirement document ──> AI Document Parsing ──> Streamlit Report Generator ──┐
                                                                               │
Business question ──> [RAG: Cortex Search over business + technical docs]      │
                          │ top-k chunks                                       │
                          v                                                    │
                  Prompt rewriter (Cortex COMPLETE) ──> precise technical prompt
                          │                                                    │
                          v                                                    │
                  Cortex Analyst (semantic model) ──> SQL                      │
                          │                                                    │
                          v                                                    │
                  Subquery extraction ──> Optimizer ──> validated SQL ──> Source image tables
                          │
                          v
                  Result + Answer + cited sources ──> Streamlit ──> Report
                          │
              low confidence ──> developer review queue
```

Platform: Snowflake (Cortex Analyst, Cortex Search, Cortex LLM functions, Snowpark Python) and Streamlit in Snowflake. Python 3.10+.

## 4. Functional requirements

### FR-1 Requirement-document parsing
- FR-1.1 Accept PDF, DOCX and plain text uploads (Streamlit file uploader), stored in an internal Snowflake stage.
- FR-1.2 Extract text with Snowflake `AI_PARSE_DOCUMENT` or `SNOWFLAKE.CORTEX.PARSE_DOCUMENT`; if unavailable in the account, fall back to a Python parser (pypdf, python-docx).
- FR-1.3 Use a Cortex LLM to produce a structured JSON: report name, business purpose, metrics (name, definition), dimensions, filters, time grain, refresh frequency, source systems mentioned, open questions.
- FR-1.4 Show the parsed JSON to the user for confirmation or edits before continuing.
- FR-1.5 Every field carries a confidence value (0 to 1). Fields below the threshold (default 0.7, configurable) are flagged for human review.

### FR-2 Knowledge base for RAG
- FR-2.1 Two document collections: `BUSINESS` (requirement docs, KPI and metric definitions, glossary, policy notes) and `TECHNICAL` (data dictionary, table and column descriptions, lineage notes, approved question-to-SQL examples, stored-procedure comments).
- FR-2.2 Ingest from a stage. Parse, then split into chunks of about 300 to 500 tokens with about 50 tokens of overlap. Store: chunk text, source file, collection, section title, table names mentioned, load timestamp.
- FR-2.3 Create a Cortex Search service over the chunk table, with `collection` and `table_names` as filterable attributes.
- FR-2.4 Re-ingest on demand from the Streamlit admin page. Re-ingesting a changed file replaces its old chunks.
- FR-2.5 Seed the knowledge base with a small, non-sensitive sample set (see section 8). No real player data and no PII in documents.

### FR-3 Retrieval and prompt rewriting (the RAG step)
- FR-3.1 For each user question, query Cortex Search twice: once filtered to `BUSINESS`, once to `TECHNICAL`. Default top-k is 4 per collection, configurable.
- FR-3.2 Call a Cortex LLM (`SNOWFLAKE.CORTEX.COMPLETE`, model configurable, default a Snowflake-hosted model available in the account) with the question and the retrieved chunks. Instruction: rewrite as one self-contained analytical question; use exact business definitions and exact table and column names from the context; do not invent fields; if the context is insufficient, return `NEEDS_CLARIFICATION` and a question for the user.
- FR-3.3 The rewritten prompt, the chunks used and their sources are stored with the request (for audit and for the UI).
- FR-3.4 If retrieval returns nothing above a relevance threshold, skip rewriting, ask the user a clarifying question, and do not call Cortex Analyst.
- FR-3.5 RAG can be switched off by a flag so the evaluation can compare both modes.

### FR-4 Text-to-SQL
- FR-4.1 Send the rewritten prompt (or the original question when RAG is off) to Cortex Analyst using a semantic model YAML stored on a stage.
- FR-4.2 Semantic model covers the sample tables in section 8: logical tables, dimensions, measures, time dimensions, synonyms, and verified queries.
- FR-4.3 Capture the generated SQL, the interpretation text and any suggestions that Cortex Analyst returns.

### FR-5 Subquery extraction and optimization
- FR-5.1 Parse the generated SQL (sqlglot) and split it into named CTEs or subqueries, so each can be reviewed and reused.
- FR-5.2 Apply safe optimizations only: remove unused columns and CTEs, push filters down, replace `SELECT *`. Show a before and after diff.
- FR-5.3 Validate every SQL before execution: single statement, `SELECT` only, no DDL or DML, only allow-listed schemas, a row limit appended (default 1000). Reject otherwise.
- FR-5.4 Run `EXPLAIN` to check that the SQL compiles before executing it.

### FR-6 Report generation and answers
- FR-6.1 Streamlit page shows: the answer in plain language, the result table, a chart chosen from the result shape, the SQL, the rewritten prompt, and the cited sources.
- FR-6.2 For a requirement document, generate a report definition (JSON): metrics, dimensions, filters and the SQL per visual. Offer download of the definition and the SQL.
- FR-6.3 Optionally generate a pipeline skeleton (a `CREATE TABLE AS` or dynamic-table statement text) for the report's BI table. Show it only; never execute it automatically.

### FR-7 Developer review queue
- FR-7.1 Any request with a low-confidence field, a `NEEDS_CLARIFICATION` result, an SQL validation failure or a negative user rating goes to a review queue table.
- FR-7.2 A developer page lists the queue, shows all artifacts for a request, and lets the developer edit the SQL or prompt, approve, and re-run.
- FR-7.3 Approved question-to-SQL pairs are added to the `TECHNICAL` knowledge base as examples and to the semantic model's verified queries (after developer confirmation).

### FR-8 Request management
- FR-8.1 Each submission creates a request row with a unique id, user, timestamp, mode (RAG on or off), status (`NEW`, `PARSED`, `RETRIEVED`, `SQL_GENERATED`, `COMPLETED`, `NEEDS_REVIEW`, `FAILED`) and all artifacts.
- FR-8.2 Users can see the history of their requests.

## 5. Non-functional requirements

- NFR-1 Safety: generated SQL is read-only and limited by FR-5.3. Maestro runs under a role with read access to the sample schema and write access only to its own Maestro schema.
- NFR-2 Environment: DEV only. Never connect to PROD or the PROD share. No credentials in code or logs; use the Snowflake session of the Streamlit-in-Snowflake app, or the existing MCP/connection configuration for local runs.
- NFR-3 Latency: end-to-end answer for a simple question in under 20 seconds on an X-Small warehouse (target, measure and report).
- NFR-4 Cost: use an X-Small warehouse, set a resource monitor or document expected credit use, and cap LLM calls per request (max 3).
- NFR-5 Observability: log each step (inputs hash, model, token counts if available, duration, outcome) to a `MAESTRO_LOG` table. No personal data in logs.
- NFR-6 Reproducibility: one `setup.sql` creates every object; one `teardown.sql` drops every object created. A README explains how to run both.
- NFR-7 Code quality: Python with type hints, unit tests (pytest) for parsing, chunking, SQL validation and prompt assembly, with Cortex calls mocked. Git-tracked, with a `.gitignore` that excludes secrets and data.
- NFR-8 Explainability: the UI always shows which documents influenced an answer.

## 6. Data and objects (proposed names, adjust to account privileges)

Database and schema: a DEV schema such as `DEVDIGITALDB.MAESTRO` (confirm the role can create schemas, stages, tables, Cortex Search services and Streamlit apps; if not, use a learning database where it can, and record which one).

| Object | Purpose |
|---|---|
| `MAESTRO_DOCS_STAGE` | uploaded and knowledge-base files |
| `MAESTRO_SEMANTIC_STAGE` | semantic model YAML |
| `KB_CHUNKS` | chunk text and metadata |
| `KB_SEARCH` | Cortex Search service over `KB_CHUNKS` |
| `REQUESTS` | one row per request, with artifacts and status |
| `REVIEW_QUEUE` | items that need a developer |
| `APPROVED_QUERIES` | approved question-to-SQL pairs |
| `EVAL_QUESTIONS`, `EVAL_RESULTS` | evaluation set and runs |
| `MAESTRO_LOG` | step log |
| `SAMPLE_*` tables | sample data for the semantic model (section 8) |

## 7. Evaluation (needed for the resume claim)

- EV-1 Build 25 to 30 evaluation questions across easy, medium and hard, each with a reference SQL and the expected result.
- EV-2 Run every question in three modes: (A) Cortex Analyst only, (B) Cortex Analyst with RAG prompt rewriting, (C) mode B plus approved examples.
- EV-3 Metrics: execution success rate, result match against the reference (exact or tolerance), clarification rate, average latency, average LLM calls.
- EV-4 Write `docs/evaluation.md` with the table of results and a short, honest reading. Report the real numbers even if RAG gives little gain.
- EV-5 Questions that depend on a business definition (for example, "active customer", "high-risk") must be present; that is where RAG should help.

## 8. Sample data and documents

Use synthetic data only. Do not use Entain player data, ARC tables or any regulated or personal data.
- Create 4 to 6 small synthetic tables (for example customers, accounts, transactions, products, dates) with 10K to 100K rows generated by SQL.
- Write 8 to 12 short documents: a glossary of business terms, 3 KPI definition sheets, a data dictionary for each table, 2 sample requirement documents (one clear, one deliberately vague), and 5 approved question-to-SQL examples.
- Include terms whose meaning is not guessable from column names (for example "active customer = at least one transaction in the last 90 days") so that retrieval has a measurable effect.

## 9. Deliverables

1. `setup.sql`, `teardown.sql`
2. Python package `maestro/` (parsing, chunking, retrieval, rewriting, Analyst client, SQL validator and optimizer, logging) and `tests/`
3. `app/streamlit_app.py` with pages: Submit, Results, Review queue, Knowledge base admin, Evaluation
4. `semantic_model/maestro_semantic_model.yaml`
5. `data/` generation script and the sample documents
6. `docs/architecture.md` (diagram and flow), `docs/evaluation.md`, `README.md`, a 5-minute demo script
7. A short slide or two to add to the existing deck showing the RAG step (optional)

## 10. Acceptance criteria

- AC-1 `setup.sql` followed by the ingestion script creates all objects and loads the sample knowledge base without errors; `teardown.sql` removes them.
- AC-2 A requirement document uploaded in the app produces a parsed JSON with confidence values and a report definition.
- AC-3 For a question that uses a business term defined only in the documents, mode B returns a correct SQL result and mode A does not, for at least 3 such questions.
- AC-4 Every answer in the UI lists the sources retrieved.
- AC-5 The SQL validator blocks DDL, DML, multi-statement input and non-allow-listed schemas (covered by tests).
- AC-6 A low-confidence or unclear request lands in the review queue, and an approved fix is added to the knowledge base.
- AC-7 `docs/evaluation.md` contains real measured results for the three modes.
- AC-8 pytest passes; no secrets in the repository.

## 11. Constraints and assumptions

- Only DEV. No PROD access, deploys or data. Scratch objects must be dropped by `teardown.sql`.
- The role for this work is `RL_DIGITAL_DEVETL_VH_W` on account PB01915 (per existing project notes). Its privileges for Cortex Search, Streamlit objects and schema creation are UNVERIFIED; check first and record the result. The warehouse is X-Small by default.
- Availability of Cortex Analyst, Cortex Search, `COMPLETE` models and `PARSE_DOCUMENT` depends on the account region. UNVERIFIED; check first and record fallbacks.
- Terminal output on this Windows machine is often swallowed: redirect command output to a file and read it.
- The original Maestro is a concept deck. No code exists, so everything here is a new build.

## 12. Open questions for the owner

1. Which database and schema may Maestro objects use? (Default proposed: a `MAESTRO` schema in DEV.)
2. Preferred LLM for rewriting and parsing, if the account allows a choice.
3. Should the Streamlit app run inside Snowflake or locally against Snowflake first?
4. Should the optional pipeline skeleton (FR-6.3) be included in the first version?
5. Target repository: create a new Git repo for Maestro? (Suggested folder: `C:\Users\Venkata.Bandaru\projects\Maestro`.)

## 13. Suggested build order

1. Check privileges and Cortex feature availability; write `setup.sql` skeleton.
2. Generate synthetic data and the sample documents.
3. Ingestion: parse, chunk, load `KB_CHUNKS`, create `KB_SEARCH`.
4. Semantic model and a plain Cortex Analyst call (mode A) with the SQL validator.
5. RAG retrieval and prompt rewriting (mode B).
6. Evaluation harness and first results.
7. Requirement-document parsing and report definition.
8. Subquery extraction and optimization.
9. Streamlit app and review queue.
10. Documentation, demo script, final evaluation.
