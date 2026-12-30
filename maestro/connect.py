"""Open a Snowflake session for local runs.

Uses SSO in the browser (externalbrowser) with settings from environment variables. It does not
read credentials from any config file. Inside Streamlit in Snowflake use the app's own session.
"""
from __future__ import annotations

import os

from .snowflake_io import ConnectorRunner


def local_runner() -> ConnectorRunner:
    import snowflake.connector

    conn = snowflake.connector.connect(
        account=os.environ["MAESTRO_SF_ACCOUNT"],
        user=os.environ["MAESTRO_SF_USER"],
        authenticator=os.environ.get("MAESTRO_SF_AUTHENTICATOR", "externalbrowser"),
        role=os.environ.get("MAESTRO_SF_ROLE", "RL_DIGITAL_DEVETL_VH_W"),
        warehouse=os.environ.get("MAESTRO_SF_WAREHOUSE", "SNOWFLAKE_LEARNING_WH"),
    )
    return ConnectorRunner(conn)


def analyst_post(runner: ConnectorRunner):
    """Return a `post(path, body)` for Cortex Analyst using the connection's session token."""
    import requests

    conn = runner._conn
    base = f"https://{conn.host}"

    def post(path: str, body: dict) -> dict:
        r = requests.post(
            base + path,
            json=body,
            headers={"Authorization": f'Snowflake Token="{conn.rest.token}"',
                     "Content-Type": "application/json"},
            timeout=60,
        )
        r.raise_for_status()
        return r.json()

    return post
