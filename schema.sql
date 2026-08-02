-- schema.sql
-- Database schema for UPI Transaction Analysis

CREATE TABLE IF NOT EXISTS upi_transactions (
    transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_date DATE NOT NULL,
    category VARCHAR(100) NOT NULL,
    transaction_type VARCHAR(20) CHECK(transaction_type IN ('credit', 'debit')) NOT NULL,
    amount DECIMAL(12,2) NOT NULL,
    balance DECIMAL(12,2) NOT NULL,
    reference_no VARCHAR(50) UNIQUE NOT NULL,
    merchant_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) CHECK(status IN ('success', 'failed', 'pending')) NOT NULL
);

-- Indexes to optimize performance on common queries
CREATE INDEX IF NOT EXISTS idx_trans_date ON upi_transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_merchant ON upi_transactions(merchant_name);
CREATE INDEX IF NOT EXISTS idx_category ON upi_transactions(category);
CREATE INDEX IF NOT EXISTS idx_status_type ON upi_transactions(status, transaction_type);
