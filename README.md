# Maestro

AI-assisted report builder on Snowflake: requirement document or business question, then RAG prompt rewriting, Cortex Analyst text-to-SQL, SQL validation, result with cited sources, and a developer review queue. Requirements: `REQUIREMENTS.md`. Architecture: `docs/architecture.md`.

DEV only. Never point it at PROD or the PROD share.

## Status
- Built and unit-tested offline (`python -m pytest`): chunking, prompts, SQL validator, optimizer, pipeline, report, scoring.
- NOT yet run on Snowflake: `setup.sql`, `data/sample_data.sql`, ingestion, Cortex Search, Analyst, the Streamlit app and the evaluation. No evaluation numbers exist yet; do not quote any.

## Run
1. `pip install -r requirements.txt`
2. Set `MAESTRO_SF_ACCOUNT`, `MAESTRO_SF_USER` (SSO opens in the browser). Optional: `MAESTRO_SF_ROLE`, `MAESTRO_SF_WAREHOUSE`, `MAESTRO_DATABASE`, `MAESTRO_SCHEMA`, `MAESTRO_LLM_MODEL`.
3. In Snowflake run, one statement at a time, section 0 of `setup.sql` and record the results in `docs/environment.md`. Then run the rest of `setup.sql` and `data/sample_data.sql`.
4. Upload `semantic_model/maestro_semantic_model.yaml` to `MAESTRO_SEMANTIC_STAGE`.
5. `python -m maestro.ingest`, then create the `KB_SEARCH` service (commented block in `setup.sql`).
6. `streamlit run app/streamlit_app.py`
7. `python -m eval.run_eval` writes `docs/evaluation_results.md`.
8. Remove everything with `teardown.sql`.

## Tests
`python -m pytest` needs no Snowflake connection. Cortex calls are faked.

## Known gaps
- Cortex Analyst REST transport (`maestro/connect.py`) is unverified; inside Streamlit in Snowflake it should use `_snowflake.send_snow_api_request`.
- Approved examples are stored but only added to the knowledge base on the next ingest with `--with-examples`. Adding them to the semantic model's verified queries is manual.
- The user rating (negative rating goes to review) has a column but no UI control yet.
- Slides for the deck and a 5-minute demo script are not written.
