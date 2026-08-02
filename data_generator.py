# data_generator.py
# Synthetic UPI transactions data generator and SQLite loader for UPI Transaction Analysis project

import csv
import datetime
import os
import random
import sqlite3

# Define data structures for realistic transaction generation
CATEGORIES_MERCHANTS = {
    'Food & Dining': [
        ('Zomato', 150, 650),
        ('Swiggy', 120, 550),
        ('Starbucks', 200, 450),
        ('KFC Cafe', 100, 400),
        ('Local Restaurant', 50, 350)
    ],
    'Shopping': [
        ('Amazon India', 300, 6000),
        ('Flipkart', 250, 5000),
        ('Myntra', 450, 3500),
        ('Local Apparel Store', 500, 3000)
    ],
    'Bills & Utilities': [
        ('Airtel Prepaid', 150, 999),
        ('Jio Fiber', 399, 1299),
        ('BESCOM Electricity', 800, 4500),
        ('Tata Play DTH', 200, 699)
    ],
    'Travel': [
        ('Uber India', 100, 850),
        ('Ola Cabs', 100, 800),
        ('MakeMyTrip', 1500, 15000),
        ('IRCTC Railways', 150, 1800)
    ],
    'Groceries': [
        ('Blinkit Grocery', 100, 1500),
        ('Zepto Instant', 80, 1200),
        ('BigBasket', 300, 3000),
        ('Local Kirana Store', 20, 500)
    ],
    'Entertainment': [
        ('BookMyShow', 250, 1500),
        ('Netflix India', 199, 649),
        ('Spotify Premium', 119, 119)
    ],
    'Peer-to-Peer': [
        ('Transfer to Friend', 20, 5000),
        ('Splitwise Settlement', 50, 1500),
        ('Family Support', 2000, 15000),
        ('Self Transfer', 500, 10000)
    ]
}

def generate_upi_data(num_rows=1200):
    print(f"Generating {num_rows} realistic UPI transactions for 2023...")
    
    start_date = datetime.date(2023, 1, 1)
    end_date = datetime.date(2023, 12, 31)
    days_range = (end_date - start_date).days
    
    # Generate sorted dates so the balance updates chronologically
    dates = []
    for _ in range(num_rows):
        random_days = random.randint(0, days_range)
        dates.append(start_date + datetime.timedelta(days=random_days))
    dates.sort()
    
    # Initial balance: 60,000 INR
    current_balance = 60000.00
    transactions = []
    
    # To track anomalies we want to explicitly inject
    anomaly_merchants = {
        'Starbucks': {'count': 0, 'sum': 0.0},
        'Local Kirana Store': {'count': 0, 'sum': 0.0},
        'BESCOM Electricity': {'count': 0, 'sum': 0.0}
    }
    
    for i, date in enumerate(dates):
        # Determine status: 91% success, 6% failed, 3% pending
        status_roll = random.random()
        if status_roll < 0.91:
            status = 'success'
        elif status_roll < 0.97:
            status = 'failed'
        else:
            status = 'pending'
            
        # Determine transaction type: 78% debit, 22% credit
        type_roll = random.random()
        if type_roll < 0.78:
            transaction_type = 'debit'
        else:
            transaction_type = 'credit'
            
        category = random.choice(list(CATEGORIES_MERCHANTS.keys()))
        
        # Override logic for Peer-to-Peer credits (e.g. Salary, Cashback)
        if transaction_type == 'credit':
            category = 'Peer-to-Peer'
            merchant_name = random.choice(['Salary Account', 'Cashback Partner', 'Refund Coordinator', 'Transfer Received'])
            # Credits can be small or large (salary)
            if random.random() < 0.08: # 8% chance it's a monthly salary/large credit
                amount = round(random.uniform(30000, 75000), 2)
            else:
                amount = round(random.uniform(50, 5000), 2)
        else:
            # Debit transaction
            merchant_info = random.choice(CATEGORIES_MERCHANTS[category])
            merchant_name, min_amt, max_amt = merchant_info
            amount = round(random.uniform(min_amt, max_amt), 2)
            
            # Record merchant stats to inject anomalies later
            if merchant_name in anomaly_merchants:
                anomaly_merchants[merchant_name]['count'] += 1
                anomaly_merchants[merchant_name]['sum'] += amount
                
        # Handle balance ledger changes for successful transactions
        if status == 'success':
            if transaction_type == 'credit':
                current_balance += amount
            else:
                # If balance is too low, force a failure or a credit instead
                if current_balance - amount < 2000:
                    if random.random() < 0.5:
                        status = 'failed'  # Insufficient balance
                    else:
                        # Convert to P2P credit
                        transaction_type = 'credit'
                        category = 'Peer-to-Peer'
                        merchant_name = 'Transfer Received'
                        amount = round(random.uniform(5000, 15000), 2)
                        current_balance += amount
                else:
                    current_balance -= amount
                    
        # Reference number generation (UPI Ref is 12 digits, starting with 3 for 2023)
        ref_no = f"3{random.randint(10000000000, 99999999999)}"
        
        transactions.append({
            'transaction_id': i + 1,
            'transaction_date': date.strftime('%Y-%m-%d'),
            'category': category,
            'transaction_type': transaction_type,
            'amount': round(amount, 2),
            'balance': round(current_balance, 2),
            'reference_no': ref_no,
            'merchant_name': merchant_name,
            'status': status
        })

    # Inject statistical anomalies (Outliers > avg + 2*stddev)
    # We want these specific merchants to have a set of tight normal transactions and then massive spikes
    # For Starbucks, average is ~325, standard deviation is ~70. We will inject amounts of 3500 and 4200.
    # For Local Kirana Store, average is ~260, standard deviation is ~140. We will inject an amount of 5000.
    # For BESCOM Electricity, average is ~2600, standard deviation is ~1000. We will inject an amount of 18000.
    
    anomaly_injections = [
        ('Starbucks', 'Food & Dining', 3800.00, '2023-04-15'),
        ('Starbucks', 'Food & Dining', 4200.00, '2023-11-22'),
        ('Local Kirana Store', 'Groceries', 5200.00, '2023-07-04'),
        ('BESCOM Electricity', 'Bills & Utilities', 19500.00, '2023-09-10')
    ]
    
    for merchant_name, category, amount, date_str in anomaly_injections:
        ref_no = f"3{random.randint(10000000000, 99999999999)}"
        
        # Deduct from running balance
        current_balance -= amount
        
        # Insert anomaly transaction at the end but we'll sort database loads by date
        transactions.append({
            'transaction_id': len(transactions) + 1,
            'transaction_date': date_str,
            'category': category,
            'transaction_type': 'debit',
            'amount': amount,
            'balance': round(current_balance, 2),
            'reference_no': ref_no,
            'merchant_name': merchant_name,
            'status': 'success'
        })
        
    # Re-sort transaction list by date to ensure proper ordering
    transactions.sort(key=lambda x: x['transaction_date'])
    
    # Re-assign transaction IDs sequentially after sorting
    for idx, t in enumerate(transactions):
        t['transaction_id'] = idx + 1
        
    return transactions

def save_to_csv(transactions, filename='upi_transactions_2023.csv'):
    keys = transactions[0].keys()
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        dict_writer = csv.DictWriter(f, fieldnames=keys)
        dict_writer.writeheader()
        dict_writer.writerows(transactions)
    print(f"Dataset successfully saved as CSV: {os.path.abspath(filename)}")

def populate_database(csv_path='upi_transactions_2023.csv', db_path='upi_transactions.db', schema_path='schema.sql'):
    print(f"Connecting to database: {db_path}...")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Load and execute schema
    print(f"Loading schema from {schema_path}...")
    with open(schema_path, 'r') as f:
        schema_sql = f.read()
    cursor.executescript(schema_sql)
    
    # Clear existing data to avoid duplicates on re-runs
    cursor.execute("DELETE FROM upi_transactions;")
    
    # Read CSV and insert into database
    print(f"Reading records from {csv_path}...")
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        to_db = [
            (
                row['transaction_id'],
                row['transaction_date'],
                row['category'],
                row['transaction_type'],
                row['amount'],
                row['balance'],
                row['reference_no'],
                row['merchant_name'],
                row['status']
            )
            for row in reader
        ]
        
    cursor.executemany(
        """INSERT INTO upi_transactions 
           (transaction_id, transaction_date, category, transaction_type, amount, balance, reference_no, merchant_name, status) 
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);""",
        to_db
    )
    
    conn.commit()
    count = cursor.execute("SELECT COUNT(*) FROM upi_transactions;").fetchone()[0]
    print(f"Database successfully populated! Loaded {count} transactions into table 'upi_transactions'.")
    conn.close()

if __name__ == '__main__':
    # 1. Generate realistic dataset
    transactions = generate_upi_data(1200)
    
    # 2. Save to raw CSV file
    save_to_csv(transactions)
    
    # 3. Import and create SQLite database
    populate_database()
