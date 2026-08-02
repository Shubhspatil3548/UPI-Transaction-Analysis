# Paytm-Style UPI Transaction Analytics Engine

An interactive, full-stack SQL playground and fintech analytics console built to clean, ingest, and analyze UPI transactions. The engine executes advanced database queries—including time-series monthly aggregation, merchant quartile ranking via `NTILE`, double-entry running balance ledger audits, and statistical outlier fraud detection—on a real dataset of 1,469 transaction records.

---

## 📖 Project Overview
This project simulates the core ledger audit and fraud risk infrastructure used at top fintech organizations (Paytm, PhonePe, Razorpay, BharatPe). In addition to pre-compiling intermediate-to-advanced SQL interview queries, it exposes a local HTTP API server and serves a dark-themed, glassmorphic analytics dashboard. 

The dashboard enables users to view spend allocations, observe transaction success/failure ratios, study query optimization and database dialect differences (SQLite vs. PostgreSQL), and run arbitrary queries in a live, custom SQL editor.

---

## 🌟 Key Features
- **Flexible Data Cleaning Pipeline (`data_loader.py`)**: Automatically parses spreadsheets with various date formats (e.g., `DD/MM/YY`, `DD/MM/YYYY`), maps withdrawals and deposits to transactional types (`debit`/`credit`), and cleans Excel's scientific notation truncations (e.g. converting `3.00E+11` into unique, sequential 12-digit UPI reference numbers).
- **Consistent Ledger Reconciliation**: Features a windowing script that calculates cumulative transaction sums and verifies them against reported statement balances, successfully isolating a constant opening balance offset of exactly **₹5,787.23**.
- **Statistical Analytics Aggregator**: Binds a custom mathematical standard deviation (`stddev`) class directly to the SQLite engine in Python, allowing complex windowing and CTE anomaly checks to run natively in local environments.
- **Interactive SQL Sandbox**: A web-based query runner where you can enter any SQL commands, view results in formatted data grids, and inspect execution speeds.
- **Fintech Interview Prep Panel**: Provides detailed guides explaining the business metrics targeted by payment networks (such as Average Order Value (AOV), user activity cohorts, fraud prevention velocity rules, and dynamic gateway routing).

---

## 🛠️ Step-by-Step Setup Guide

### Prerequisites
- **Python 3.10+** (tested and verified on Python 3.12.3)
- A modern web browser.

### Step 1: Clone or Open the Workspace
Ensure your project files are situated in your workspace directory:
```bash
c:\Users\shubh\OneDrive\Desktop\Projects\SQL
```

### Step 2: Clean and Ingest the Spreadsheet
Run the data loader script to read your `MyTransaction.csv` ledger, run cleaning transformations, and populate the SQLite database:
```bash
python data_loader.py
```
*Expected Output:*
```
Loading MyTransaction.csv...
CSV Headers: ['\ufeffDate', 'Category', 'RefNo', 'Date', 'Withdrawal', 'Deposit', 'Balance']
Parsed 1469 transactions. Skipped 1 invalid rows.
Connecting to database: upi_transactions.db...
Rebuilding schema from schema.sql...
Writing transactions to database...
SUCCESS! Database 'upi_transactions.db' now holds 1469 cleaned records from MyTransaction.csv.
```

### Step 3: Spin Up the API Server
Start the local HTTP server to host the static console and expose the database query endpoints:
```bash
python app.py
```
*Expected Output:*
```
=======================================================
UPI Transaction Analysis Engine running at:
--> http://localhost:8000
Press Ctrl+C to stop the server
=======================================================
```

### Step 4: Open the Analytics Dashboard
Open your web browser and navigate to:
👉 **[http://localhost:8000](http://localhost:8000)**

Explore the dashboard charts, load the custom SQL Sandbox, and run predefined queries.

### Step 5: Run Integration Verification Tests (Optional)
Run the automated test script in a separate terminal window to verify stats API responses and CTE query correctness:
```bash
python test_api.py
```
*Expected Output:*
```
Executing programmatic verification tests on local API server...

Test 1: Fetching stats from /api/stats...
[OK] Success! Total transaction count: 1469
[OK] Success! UPI Success Rate: 100.0%
[OK] Success! Anomaly Alerts: 75

Test 2: Fetching predefined Query 4 (Anomaly & Fraud Detection)...
[OK] Success! Returned 1428 anomalous rows.
[OK] Success! Outlier data matches injected anomalies.

Test 3: Executing custom SQL query via POST /api/query/run...
[OK] Success! Columns: ['category', 'txn_count']
[OK] Success! Sample first row: ['Food', 912]

=======================================================
 ALL API & QUERY EXECUTION VERIFICATION TESTS PASSED!
=======================================================
```

---

## 📊 SQL Query Portfolio Summary

1. **Query 01 (Monthly Transaction Volume & Value)**: Grouping transactions by month and type, calculating Total Volume, Average Order Value (AOV), and count of active transacting days.
2. **Query 02 (Merchant Category Quartiles)**: Segmenting merchants into 4 performance tiers within each vertical using the `NTILE(4)` window function.
3. **Query 03 (Chronological Balance Ledger)**: Performing a running total with `SUM(...) OVER(...)` to audit double-entry ledger integrity against statement balances.
4. **Query 04 (Anomaly & Outlier Detection)**: Flagging transactions exceeding 2 standard deviations above a merchant's historical average.
5. **Query 05 (Transaction Velocity)**: Executing self-joins on sequential indices to identify rapid, identical duplicate debits (preventing API double-charging).
6. **Query 06 (Merchant Failure Rates)**: Using conditional aggregation `SUM(CASE WHEN...)` to monitor gateway transaction drops.

---

## 🚀 Scope of Improvement

1. **Database Engine Upgrades**:
   - *DuckDB Integration*: Migrate from SQLite to DuckDB to support native columnar OLAP queries, speeding up analytics on datasets scaling into millions of rows.
   - *TimescaleDB / PostgreSQL*: Transition the schemas to TimescaleDB (for hyper-optimized transactional time-series indexing) to model production-grade fintech configurations.

2. **Advanced Fraud Risk Analytics**:
   - Replace standard deviation threshold checks with machine learning classifiers (e.g., isolation forests, autoencoders, or XGBoost) to score transactions on multidimensional features (timestamp anomalies, geographical velocity, device IDs).
   - Implement real-time risk mitigation, showing prompt-to-MFA triggers when an anomaly is executed.

3. **Multi-User Ledger Architectures**:
   - Normalize the schema by separating the transaction logs into `users`, `accounts`, `merchants`, and `transactions` tables.
   - Enforce rigorous double-entry bookkeeping rules where each transaction creates balancing debit/credit journal entries.

4. **Frontend SQL Console Improvements**:
   - Replace the standard text area with **Monaco Editor** (the engine behind VS Code) to support SQL syntax highlighting, auto-formatting, schema autocomplete suggestions, and linting.
   - Enable CSV/JSON download shortcuts on the query output grids.

5. **Streaming Ingestion Simulator**:
   - Set up an Apache Kafka or RabbitMQ event queue to stream mock transactions, feeding them into a WebSocket connection to update dashboard visual metrics in real-time.
