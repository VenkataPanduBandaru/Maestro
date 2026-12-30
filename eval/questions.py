"""Evaluation set (EV-1, EV-5). Reference SQL is UNVERIFIED until run on the sample data."""
from __future__ import annotations

S = "DEVDIGITALDB.MAESTRO"
T, A, C, P = (f"{S}.SAMPLE_TRANSACTIONS", f"{S}.SAMPLE_ACCOUNTS", f"{S}.SAMPLE_CUSTOMERS", f"{S}.SAMPLE_PRODUCTS")
TA = f"{T} t JOIN {A} a ON t.ACCOUNT_ID = a.ACCOUNT_ID"
TAC = f"{TA} JOIN {C} c ON a.CUSTOMER_ID = c.CUSTOMER_ID"
NET = "SUM(IFF(t.TXN_TYPE = 'PURCHASE', t.AMOUNT, -t.AMOUNT))"
OK_ACC = "a.IS_FLAGGED = FALSE AND a.STATUS <> 'CLOSED'"

# (difficulty, needs_definition, question, reference_sql)
QUESTIONS: list[tuple[str, bool, str, str]] = [
    # Easy: answerable from column names alone
    ("easy", False, "How many customers are there?", f"SELECT COUNT(*) FROM {C}"),
    ("easy", False, "How many customers are in each region?", f"SELECT REGION, COUNT(*) FROM {C} GROUP BY REGION"),
    ("easy", False, "How many customers are in each tier?", f"SELECT TIER, COUNT(*) FROM {C} GROUP BY TIER"),
    ("easy", False, "How many products are in each category?", f"SELECT CATEGORY, COUNT(*) FROM {P} GROUP BY CATEGORY"),
    ("easy", False, "How many transactions are there in total?", f"SELECT COUNT(*) FROM {T}"),
    ("easy", False, "How many accounts have status SUSPENDED?", f"SELECT COUNT(*) FROM {A} WHERE STATUS = 'SUSPENDED'"),
    ("easy", False, "What is the average list price of products?", f"SELECT AVG(LIST_PRICE) FROM {P}"),
    ("easy", False, "How many refund transactions are there?", f"SELECT COUNT(*) FROM {T} WHERE TXN_TYPE = 'REFUND'"),
    # Medium: joins and aggregates, still no hidden definitions
    ("medium", False, "What is the total purchase amount by product category?",
     f"SELECT p.CATEGORY, SUM(t.AMOUNT) FROM {T} t JOIN {P} p ON t.PRODUCT_ID = p.PRODUCT_ID WHERE t.TXN_TYPE = 'PURCHASE' GROUP BY p.CATEGORY"),
    ("medium", False, "How many transactions does each customer region have?",
     f"SELECT c.REGION, COUNT(*) FROM {TAC} GROUP BY c.REGION"),
    ("medium", False, "What is the total purchase amount per customer tier?",
     f"SELECT c.TIER, SUM(t.AMOUNT) FROM {TAC} WHERE t.TXN_TYPE = 'PURCHASE' GROUP BY c.TIER"),
    ("medium", False, "How many distinct customers have at least one transaction?",
     f"SELECT COUNT(DISTINCT a.CUSTOMER_ID) FROM {TA}"),
    ("medium", False, "What is the average purchase amount per product category?",
     f"SELECT p.CATEGORY, AVG(t.AMOUNT) FROM {T} t JOIN {P} p ON t.PRODUCT_ID = p.PRODUCT_ID WHERE t.TXN_TYPE = 'PURCHASE' GROUP BY p.CATEGORY"),
    ("medium", False, "How many flagged accounts are there per account status?",
     f"SELECT STATUS, COUNT(*) FROM {A} WHERE IS_FLAGGED = TRUE GROUP BY STATUS"),
    ("medium", False, "How many customers signed up in the last 365 days?",
     f"SELECT COUNT(*) FROM {C} WHERE SIGNUP_DATE >= DATEADD(day, -365, CURRENT_DATE())"),
    # Hard, definition-dependent (EV-5): the answer needs a business term only the documents define
    ("hard", True, "How many active customers are there?",
     f"SELECT COUNT(DISTINCT a.CUSTOMER_ID) FROM {TA} WHERE t.TXN_TYPE = 'PURCHASE' AND t.TXN_DATE >= DATEADD(day, -90, CURRENT_DATE())"),
    ("hard", True, "How many active customers are there in each region?",
     f"SELECT c.REGION, COUNT(DISTINCT c.CUSTOMER_ID) FROM {TAC} WHERE t.TXN_TYPE = 'PURCHASE' AND t.TXN_DATE >= DATEADD(day, -90, CURRENT_DATE()) GROUP BY c.REGION"),
    ("hard", True, "What is the net revenue for the last 12 months?",
     f"SELECT {NET} FROM {TA} WHERE {OK_ACC} AND t.TXN_DATE >= DATEADD(month, -12, CURRENT_DATE())"),
    ("hard", True, "What is the net revenue by customer region?",
     f"SELECT c.REGION, {NET} FROM {TAC} WHERE {OK_ACC} GROUP BY c.REGION"),
    ("hard", True, "What is the net revenue per month for the last 12 months?",
     f"SELECT DATE_TRUNC('month', t.TXN_DATE), {NET} FROM {TA} WHERE {OK_ACC} AND t.TXN_DATE >= DATEADD(month, -12, CURRENT_DATE()) GROUP BY 1"),
    ("hard", True, "How many high-value customers are there?",
     f"SELECT COUNT(*) FROM (SELECT a.CUSTOMER_ID FROM {TA} WHERE t.TXN_DATE >= DATEADD(day, -365, CURRENT_DATE()) GROUP BY a.CUSTOMER_ID HAVING {NET} > 1000)"),
    ("hard", True, "How many dormant customers do we have?",
     f"SELECT COUNT(DISTINCT a.CUSTOMER_ID) FROM {A} a WHERE a.STATUS = 'OPEN' AND NOT EXISTS (SELECT 1 FROM {T} t WHERE t.ACCOUNT_ID = a.ACCOUNT_ID AND t.TXN_DATE >= DATEADD(day, -180, CURRENT_DATE()))"),
    ("hard", True, "What is the refund rate by product category, excluding flagged accounts?",
     f"SELECT p.CATEGORY, 100 * AVG(IFF(t.TXN_TYPE = 'REFUND', 1, 0)) FROM {TA} JOIN {P} p ON t.PRODUCT_ID = p.PRODUCT_ID WHERE a.IS_FLAGGED = FALSE GROUP BY p.CATEGORY"),
    ("hard", True, "How many active customers are in each tier?",
     f"SELECT c.TIER, COUNT(DISTINCT c.CUSTOMER_ID) FROM {TAC} WHERE t.TXN_TYPE = 'PURCHASE' AND t.TXN_DATE >= DATEADD(day, -90, CURRENT_DATE()) GROUP BY c.TIER"),
    ("hard", True, "What is the net revenue by product category?",
     f"SELECT p.CATEGORY, {NET} FROM {TA} JOIN {P} p ON t.PRODUCT_ID = p.PRODUCT_ID WHERE {OK_ACC} GROUP BY p.CATEGORY"),
    ("hard", True, "How many dormant customers are there per region?",
     f"SELECT c.REGION, COUNT(DISTINCT a.CUSTOMER_ID) FROM {A} a JOIN {C} c ON a.CUSTOMER_ID = c.CUSTOMER_ID WHERE a.STATUS = 'OPEN' AND NOT EXISTS (SELECT 1 FROM {T} t WHERE t.ACCOUNT_ID = a.ACCOUNT_ID AND t.TXN_DATE >= DATEADD(day, -180, CURRENT_DATE())) GROUP BY c.REGION"),
]
