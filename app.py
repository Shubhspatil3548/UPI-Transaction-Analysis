# app.py
# Backend API and HTTP Server for UPI Transaction Analysis

import http.server
import json
import math
import os
import sqlite3
import time
import urllib.parse

PORT = 8000
DB_FILE = 'upi_transactions.db'

# Define standard deviation aggregate function for SQLite
class SQLiteStdDev:
    def __init__(self):
        self.values = []

    def step(self, value):
        if value is not None:
            try:
                self.values.append(float(value))
            except (ValueError, TypeError):
                pass

    def finalize(self):
        n = len(self.values)
        if n < 2:
            return 0.0
        mean = sum(self.values) / n
        variance = sum((x - mean) ** 2 for x in self.values) / (n - 1)
        return math.sqrt(variance)

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    # Register custom standard deviation function
    conn.create_aggregate("stddev", 1, SQLiteStdDev)
    conn.row_factory = sqlite3.Row
    return conn

# Predefined queries lookup
PREDEFINED_QUERIES = {
    "1": """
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
    """,
    "2": """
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
    """,
    "3": """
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
    """,
    "4": """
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
    """,
    "5": """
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
    """,
    "6": """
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
    """
}

class UPIRequestHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Override to suppress default HTTP logs in terminal unless desired
        pass
        
    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        
        # Route: Serve frontend app root
        if path == '/' or path == '/index.html':
            self.serve_static_file('static/index.html', 'text/html')
            return
            
        # Route: Serve static styles and scripts
        elif path.startswith('/static/'):
            # Security check: prevent directory traversal
            clean_path = os.path.normpath(path.lstrip('/'))
            if not clean_path.startswith('static' + os.sep) and not clean_path.startswith('static/'):
                self.send_error(403, "Access Denied")
                return
                
            mime_type = 'text/plain'
            if clean_path.endswith('.css'):
                mime_type = 'text/css'
            elif clean_path.endswith('.js'):
                mime_type = 'application/javascript'
            elif clean_path.endswith('.html'):
                mime_type = 'text/html'
            elif clean_path.endswith('.png'):
                mime_type = 'image/png'
            elif clean_path.endswith('.ico'):
                mime_type = 'image/x-icon'
                
            self.serve_static_file(clean_path, mime_type)
            return
            
        # API Route: Fetch DB Overview Statistics
        elif path == '/api/stats':
            self.handle_api_stats()
            return
            
        # API Route: Run predefined analytical queries
        elif path.startswith('/api/query/predefined/'):
            query_id = path.split('/')[-1]
            if query_id in PREDEFINED_QUERIES:
                self.execute_sql_query(PREDEFINED_QUERIES[query_id])
            else:
                self.send_json_response({"success": False, "error": f"Predefined query {query_id} not found"}, 404)
            return
            
        # Fallback to 404
        self.send_error(404, "File Not Found")

    def do_POST(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        
        # API Route: Run custom query
        if path == '/api/query/run':
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            
            try:
                data = json.loads(post_data.decode('utf-8'))
                query = data.get('query', '')
                if not query.strip():
                    self.send_json_response({"success": False, "error": "Query parameter is required"}, 400)
                    return
                self.execute_sql_query(query)
            except json.JSONDecodeError:
                self.send_json_response({"success": False, "error": "Invalid JSON body"}, 400)
            except Exception as e:
                self.send_json_response({"success": False, "error": f"Error parsing request: {str(e)}"}, 500)
            return
            
        self.send_error(404, "Endpoint Not Found")

    def serve_static_file(self, filepath, mime_type):
        if not os.path.exists(filepath):
            self.send_error(404, f"File {filepath} not found")
            return
        
        try:
            with open(filepath, 'rb') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', mime_type)
            self.send_header('Content-Length', len(content))
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self.send_error(500, f"Error reading file: {str(e)}")

    def send_json_response(self, data, status_code=200):
        try:
            response_bytes = json.dumps(data).encode('utf-8')
            self.send_response(status_code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', len(response_bytes))
            self.end_headers()
            self.wfile.write(response_bytes)
        except Exception as e:
            self.log_error("JSON conversion failure: %s", str(e))

    def handle_api_stats(self):
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # 1. Total Success Volume
            cursor.execute("SELECT SUM(amount) FROM upi_transactions WHERE status = 'success' AND transaction_type = 'debit';")
            total_debit_volume = cursor.fetchone()[0] or 0.0
            
            # 2. Total Transactions count
            cursor.execute("SELECT COUNT(*) FROM upi_transactions;")
            total_count = cursor.fetchone()[0] or 0
            
            # 3. Success Rate
            cursor.execute("SELECT COUNT(*) FROM upi_transactions WHERE status = 'success';")
            success_count = cursor.fetchone()[0] or 0
            success_rate = round((success_count / total_count * 100), 2) if total_count > 0 else 0.0
            
            # 4. Average Debit value (Average Ticket Size)
            cursor.execute("SELECT AVG(amount) FROM upi_transactions WHERE status = 'success' AND transaction_type = 'debit';")
            avg_debit = cursor.fetchone()[0] or 0.0
            
            # 5. Anomaly Counts (Debit transactions that are > avg + 2*stddev grouped by merchant)
            # Execute the anomaly CTE to count total anomalous rows
            anomaly_query = """
            WITH merchant_stats AS (
                SELECT merchant_name, AVG(amount) AS avg_amt, stddev(amount) AS std_amt
                FROM upi_transactions
                WHERE transaction_type = 'debit' AND status = 'success'
                GROUP BY merchant_name
                HAVING COUNT(*) >= 5
            )
            SELECT COUNT(*) 
            FROM upi_transactions t
            JOIN merchant_stats ms ON t.merchant_name = ms.merchant_name
            WHERE t.status = 'success' 
              AND t.amount > ms.avg_amt + (2 * ms.std_amt);
            """
            cursor.execute(anomaly_query)
            anomaly_count = cursor.fetchone()[0] or 0
            
            # 6. Category breakdown for quick dashboard charts
            category_query = """
            SELECT category, SUM(amount) as val 
            FROM upi_transactions 
            WHERE status = 'success' AND transaction_type = 'debit' 
            GROUP BY category;
            """
            cursor.execute(category_query)
            categories = [{"category": row['category'], "amount": round(row['val'], 2)} for row in cursor.fetchall()]
            
            conn.close()
            
            self.send_json_response({
                "success": True,
                "metrics": {
                    "total_debit_volume": round(total_debit_volume, 2),
                    "total_transactions": total_count,
                    "success_rate": success_rate,
                    "avg_debit_value": round(avg_debit, 2),
                    "anomalies_count": anomaly_count
                },
                "categories": categories
            })
            
        except Exception as e:
            self.send_json_response({"success": False, "error": f"Database statistics error: {str(e)}"}, 500)

    def execute_sql_query(self, query):
        start_time = time.time()
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(query)
            
            # Check if this is a SELECT query (returns rows) or DDL/DML query (no columns description)
            if cursor.description:
                columns = [desc[0] for desc in cursor.description]
                rows = [list(row) for row in cursor.fetchall()]
                conn.close()
                
                execution_time = (time.time() - start_time) * 1000
                self.send_json_response({
                    "success": True,
                    "columns": columns,
                    "rows": rows,
                    "row_count": len(rows),
                    "execution_time_ms": round(execution_time, 2)
                })
            else:
                conn.commit()
                row_changes = conn.changes()
                conn.close()
                
                execution_time = (time.time() - start_time) * 1000
                self.send_json_response({
                    "success": True,
                    "message": f"Query executed successfully. Rows modified: {row_changes}",
                    "columns": ["message"],
                    "rows": [[f"Query completed in {round(execution_time, 2)}ms. Row changes: {row_changes}"]],
                    "row_count": row_changes,
                    "execution_time_ms": round(execution_time, 2)
                })
                
        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            self.send_json_response({
                "success": False,
                "error": str(e),
                "execution_time_ms": round(execution_time, 2)
            }, 400)

def run_server():
    server_address = ('', PORT)
    httpd = http.server.HTTPServer(server_address, UPIRequestHandler)
    print(f"\n=======================================================")
    print(f"UPI Transaction Analysis Engine running at:")
    print(f"--> http://localhost:{PORT}")
    print(f"Press Ctrl+C to stop the server")
    print(f"=======================================================\n")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping UPI API Server...")
        httpd.server_close()

if __name__ == '__main__':
    # Ensure static directory exists
    os.makedirs('static', exist_ok=True)
    
    # Run the server
    run_server()
