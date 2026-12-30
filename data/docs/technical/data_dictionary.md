# SAMPLE_CUSTOMERS
One row per customer. CUSTOMER_ID (key), CUSTOMER_NAME, REGION (North, South, East, West), TIER (STANDARD, SILVER, GOLD), SIGNUP_DATE.
# SAMPLE_ACCOUNTS
One row per account. ACCOUNT_ID (key), CUSTOMER_ID (joins SAMPLE_CUSTOMERS), STATUS (OPEN, SUSPENDED, CLOSED), IS_FLAGGED (boolean). A customer can have several accounts.
# SAMPLE_TRANSACTIONS
One row per transaction. TXN_ID (key), ACCOUNT_ID (joins SAMPLE_ACCOUNTS), PRODUCT_ID (joins SAMPLE_PRODUCTS), TXN_DATE, AMOUNT (always positive), TXN_TYPE (PURCHASE or REFUND). Refund amounts are stored as positive numbers, so subtract them when computing net values.
# SAMPLE_PRODUCTS
One row per product. PRODUCT_ID (key), PRODUCT_NAME, CATEGORY (Fiction, Games, Music, Tools, Travel), LIST_PRICE.
# Join path
SAMPLE_TRANSACTIONS -> SAMPLE_ACCOUNTS on ACCOUNT_ID -> SAMPLE_CUSTOMERS on CUSTOMER_ID. All tables are in DEVDIGITALDB.MAESTRO.
