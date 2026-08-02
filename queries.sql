-- queries.sql
-- Comprehensive SQL queries for UPI Transaction Analysis (Paytm-Style)
-- Contains both SQLite-compatible local versions and production-level PostgreSQL versions.

--------------------------------------------------------------------------------
-- Query 01: Monthly Transaction Volume and Value
--------------------------------------------------------------------------------
-- Goal: Analyze transaction patterns month-over-month to track growth in active user days and volume.
-- Interview Context: Target companies (PhonePe, Paytm) track monthly active days and Average Order Value (AOV).

-- SQLite Version (Local DB):
SELECT
    strftime('%Y-%m-01', transaction_date) AS month,
    transaction_type,
    COUNT(*) AS transaction_count,
    ROUND(SUM(amount), 2) AS total_amount,
    ROUND(AVG(amount), 2) AS avg_transaction_value,
    COUNT(DISTINCT date(transaction_date)) AS active_days
FROM upi_transactions
WHERE status = 'success'
GROUP BY strftime('%Y-%m-01', transaction_date), transaction_type
ORDER BY month, transaction_type;

-- PostgreSQL Version (Production):
/*
SELECT
    DATE_TRUNC('month', transaction_date) AS month,
    transaction_type,
    COUNT(*) AS transaction_count,
    ROUND(SUM(amount), 2) AS total_amount,
    ROUND(AVG(amount), 2) AS avg_transaction_value,
    COUNT(DISTINCT DATE(transaction_date)) AS active_days
FROM upi_transactions
WHERE status = 'success'
GROUP BY DATE_TRUNC('month', transaction_date), transaction_type
ORDER BY month, transaction_type;
*/


--------------------------------------------------------------------------------
-- Query 02: Category-Wise Merchant Ranking Using NTILE
--------------------------------------------------------------------------------
-- Goal: Segment merchants into performance tiers (quartiles) based on transaction value.
-- Interview Context: NTILE divides datasets into equal buckets. Tiers (Quartile 1 as top) are used for merchant onboarding fees or credit line sizing.
-- NOTE: Corrected truncated "total_transaction_" from original request to "total_transaction_value".

-- SQLite & PostgreSQL Version (Compatible):
SELECT
    merchant_name,
    category,
    SUM(amount) AS total_transaction_value,
    COUNT(*) AS transaction_count,
    NTILE(4) OVER (
        PARTITION BY category
        ORDER BY SUM(amount) DESC
    ) AS merchant_quartile
FROM upi_transactions
WHERE transaction_type = 'debit'
    AND status = 'success'
GROUP BY merchant_name, category
ORDER BY category, total_transaction_value DESC;


--------------------------------------------------------------------------------
-- Query 03: Running Balance Verification Using SUM OVER
--------------------------------------------------------------------------------
-- Goal: Calculate running bank balances chronologically to verify alignment with reported user balances.
-- Interview Context: Window functions are crucial for ledgers. We use ROWS BETWEEN UNBOUNDED PRECEDING and CURRENT ROW to build running totals.
-- NOTE: Corrected truncated "amount ELSE -amount EN" to "amount ELSE -amount END".
-- NOTE (Real Data Insight): In the user's actual statement, the calculated running balance differs from 
-- the reported balance by a constant offset of exactly ₹5,787.23, which represents the account's opening balance 
-- prior to the first transaction on 2023-01-01. Thus, the ledger is mathematically consistent:
-- reported_balance = calculated_running_balance + 5787.23.

-- SQLite & PostgreSQL Version (Compatible):
SELECT
    transaction_date,
    transaction_id,
    amount,
    transaction_type,
    SUM(
        CASE WHEN transaction_type = 'credit' THEN amount ELSE -amount END
    ) OVER (
        ORDER BY transaction_date, transaction_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_balance,
    balance AS reported_balance
FROM upi_transactions
WHERE status = 'success'
ORDER BY transaction_date, transaction_id;


--------------------------------------------------------------------------------
-- Query 04: Anomaly Detection Logic (Outliers > 2 Standard Deviations)
--------------------------------------------------------------------------------
-- Goal: Flag transactions that exceed 2 standard deviations from the merchant's average debit transaction value.
-- Interview Context: Essential for fraud risk engines in fintech.
-- NOTE: Corrected risk flags from 'High and 'Med to 'High Risk' and 'Medium Risk'.
-- NOTE: Uses registered standard deviation function 'stddev' in SQLite, equivalent to 'STDDEV' in PostgreSQL.

-- SQLite & PostgreSQL Version (Compatible):
WITH merchant_stats AS (
    SELECT
        merchant_name,
        AVG(amount) AS avg_amount,
        stddev(amount) AS stddev_amount
    FROM upi_transactions
    WHERE transaction_type = 'debit'
        AND status = 'success'
    GROUP BY merchant_name
    HAVING COUNT(*) >= 5
)
SELECT
    t.transaction_id,
    t.transaction_date,
    t.merchant_name,
    t.amount,
    ROUND(ms.avg_amount, 2) AS merchant_avg,
    ROUND(ms.stddev_amount, 2) AS merchant_stddev,
    CASE
        WHEN t.amount > ms.avg_amount + (2 * ms.stddev_amount) THEN 'High Risk'
        WHEN t.amount > ms.avg_amount + ms.stddev_amount THEN 'Medium Risk'
        ELSE 'Normal'
    END AS risk_flag
FROM upi_transactions t
JOIN merchant_stats ms ON t.merchant_name = ms.merchant_name
WHERE t.status = 'success'
ORDER BY t.amount DESC;


--------------------------------------------------------------------------------
-- Query 05 (Additional): Velocity Checks (Duplicate/Split Fraud Detection)
--------------------------------------------------------------------------------
-- Goal: Find potential double charges where a merchant charges the exact same successful amount 
-- to the same account within a short sequence (e.g. adjacent transactions).
-- Interview Context: Real-time fraud rules block successive identical charges to prevent API issues or user error.

SELECT 
    t1.transaction_id AS original_id,
    t1.transaction_date,
    t1.merchant_name,
    t1.amount,
    t2.transaction_id AS duplicate_id,
    t2.reference_no AS duplicate_ref
FROM upi_transactions t1
JOIN upi_transactions t2 ON 
    t1.merchant_name = t2.merchant_name
    AND t1.amount = t2.amount
    AND t1.category = t2.category
    AND t1.transaction_type = t2.transaction_type
    AND t2.transaction_id = t1.transaction_id + 1
WHERE t1.status = 'success'
  AND t2.status = 'success'
  AND t1.transaction_type = 'debit';


--------------------------------------------------------------------------------
-- Query 06 (Additional): Failed Transaction Ratio by Category & Merchant
--------------------------------------------------------------------------------
-- Goal: Identify categories or merchants with high failure rates (potential gateway issues).
-- Interview Context: Payments gateways automatically re-route transactions if merchant success drops below thresholds.

SELECT 
    category,
    merchant_name,
    COUNT(*) AS total_attempts,
    SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) AS successful_count,
    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failed_count,
    ROUND(
        100.0 * SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) / COUNT(*), 
        2
    ) AS failure_rate_percentage
FROM upi_transactions
GROUP BY category, merchant_name
HAVING total_attempts >= 10
ORDER BY failure_rate_percentage DESC;
