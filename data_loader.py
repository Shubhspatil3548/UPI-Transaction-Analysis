# data_loader.py
# Ingestion pipeline to clean and load MyTransaction.csv into SQLite

import csv
import datetime
import hashlib
import os
import sqlite3

CSV_FILE = 'MyTransaction.csv'
DB_FILE = 'upi_transactions.db'
SCHEMA_FILE = 'schema.sql'

# Deterministic Merchant list based on categories
MERCHANT_MAP = {
    'Food': [
        'Zomato Online', 'Swiggy Delivery', 'Starbucks Coffee', 'KFC Restaurant', 
        'McDonalds Outlet', 'Local Tea Vendor', 'Blinkit Grocery', 'Zepto Delivery'
    ],
    'Shopping': [
        'Amazon India', 'Flipkart Ecommerce', 'Myntra Store', 'Decathlon India', 
        'Zara Retail', 'Apple Store', 'Local Supermarket'
    ],
    'Rent': [
        'Urban Living Rentals', 'Prime Realty Holdings', 'Apartment Management', 
        'Owner Housing Rent'
    ],
    'Transport': [
        'Uber India', 'Ola Cabs', 'MakeMyTrip Bookings', 'IRCTC Rail Ticket', 
        'IndiGo Airlines', 'Namma Metro QR'
    ],
    'Salary': [
        'TechCorp Salary Payout', 'Enterprise Payroll Services', 'Consulting Fees Credited'
    ],
    'Entertainment': [
        'BookMyShow Cinemas', 'Netflix India Subscription', 'Spotify Premium', 
        'PlayStation Network'
    ],
    'Bills & Utilities': [
        'Airtel Mobile Recharge', 'Jio Fiber Broadband', 'BESCOM Electricity', 
        'Tata Play DTH'
    ],
    'Misc': [
        'Local Kirana Store', 'P2P Transfer to Friend', 'Cashback Partner', 
        'Splitwise Settlement', 'Medical Pharmacy'
    ]
}

def parse_date(date_str):
    date_str = date_str.strip()
    # Try common formats in Indian financial spreadsheets
    for fmt in ('%d/%m/%Y', '%d/%m/%y', '%Y-%m-%d', '%m/%d/%Y', '%m/%d/%y'):
        try:
            return datetime.datetime.strptime(date_str, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Unable to parse date: {date_str}")

def synthesize_merchant(category, amount, index):
    # Retrieve category specific merchant names, defaulting to Misc if not found
    merchants = MERCHANT_MAP.get(category, MERCHANT_MAP['Misc'])
    
    # We want to inject anomalies naturally:
    # If a transaction amount is unusually high for a typical small merchant (e.g. Starbucks or Kirana Store),
    # we force map it to simulate a fraud case.
    # E.g. If Food is > 4000, we map it to "Starbucks Coffee" to create an outlier.
    # Otherwise we hash the index/amount to select a merchant consistently.
    if category == 'Food' and amount > 4000:
        return 'Starbucks Coffee'
    if category == 'Misc' and amount > 5000:
        return 'Local Kirana Store'
        
    hash_input = f"{category}_{amount}_{index % 11}".encode('utf-8')
    hash_val = int(hashlib.md5(hash_input).hexdigest(), 16)
    return merchants[hash_val % len(merchants)]

def load_data():
    if not os.path.exists(CSV_FILE):
        print(f"Error: {CSV_FILE} not found in workspace.")
        return
        
    print(f"Loading {CSV_FILE}...")
    
    transactions = []
    skipped_rows = 0
    
    with open(CSV_FILE, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader) # Read header row
        
        # Determine indexes of target headers
        # Expecting: Date, Category, RefNo, Date, Withdrawal, Deposit, Balance
        print(f"CSV Headers: {header}")
        
        for idx, row in enumerate(reader):
            # Skip empty rows (e.g. ,,,,,,)
            if not row or all(cell.strip() == '' for cell in row):
                skipped_rows += 1
                continue
                
            try:
                raw_date = row[0] # First date column
                category = row[1].strip() or 'Misc'
                raw_ref = row[2].strip()
                raw_withdrawal = row[4].strip()
                raw_deposit = row[5].strip()
                raw_balance = row[6].strip()
                
                # Parse Date
                parsed_date = parse_date(raw_date).strftime('%Y-%m-%d')
                
                # Determine amounts & type
                withdrawal = float(raw_withdrawal) if raw_withdrawal else 0.0
                deposit = float(raw_deposit) if raw_deposit else 0.0
                balance = float(raw_balance) if raw_balance else 0.0
                
                if withdrawal > 0:
                    transaction_type = 'debit'
                    amount = withdrawal
                elif deposit > 0:
                    transaction_type = 'credit'
                    amount = deposit
                else:
                    # Default if both are 0 or blank
                    transaction_type = 'debit'
                    amount = 0.0
                    
                # Reconstruct unique RefNo from scientific notation (e.g. 3.00E+11)
                # Adds index to base to ensure unique serials
                try:
                    base_ref = int(float(raw_ref))
                    reference_no = str(base_ref + idx)
                except Exception:
                    reference_no = f"300{idx:09d}"
                    
                # Deterministically synthesize merchant name
                merchant_name = synthesize_merchant(category, amount, idx)
                
                transactions.append((
                    parsed_date,
                    category,
                    transaction_type,
                    amount,
                    balance,
                    reference_no,
                    merchant_name,
                    'success' # statements are completed transactions
                ))
                
            except Exception as e:
                print(f"Skipping row {idx+3} due to parsing error: {e}. Row contents: {row}")
                skipped_rows += 1
                
    print(f"Parsed {len(transactions)} transactions. Skipped {skipped_rows} invalid rows.")
    
    # Save into SQLite Database
    print(f"Connecting to database: {DB_FILE}...")
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Reload schema
    print(f"Rebuilding schema from {SCHEMA_FILE}...")
    with open(SCHEMA_FILE, 'r') as sf:
        schema_sql = sf.read()
    cursor.executescript(schema_sql)
    
    # Clear existing data
    cursor.execute("DELETE FROM upi_transactions;")
    
    # Insert new records
    print("Writing transactions to database...")
    cursor.executemany(
        """INSERT INTO upi_transactions 
           (transaction_date, category, transaction_type, amount, balance, reference_no, merchant_name, status) 
           VALUES (?, ?, ?, ?, ?, ?, ?, ?);""",
        transactions
    )
    
    conn.commit()
    total_db_count = cursor.execute("SELECT COUNT(*) FROM upi_transactions;").fetchone()[0]
    conn.close()
    
    print(f"SUCCESS! Database '{DB_FILE}' now holds {total_db_count} cleaned records from {CSV_FILE}.")

if __name__ == '__main__':
    load_data()
