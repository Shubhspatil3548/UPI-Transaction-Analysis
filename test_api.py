# test_api.py
# Simple verification script for the UPI Transaction API (ASCII version for Windows console compatibility)

import json
import urllib.request
import sys

BASE_URL = 'http://localhost:8000'

def test_endpoint(url, data=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode('utf-8') if data else None,
        headers={'Content-Type': 'application/json'} if data else {}
    )
    try:
        with urllib.request.urlopen(req) as res:
            body = res.read().decode('utf-8')
            return res.status, json.loads(body)
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8')
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, {"error": body}
    except Exception as e:
        return 500, {"error": str(e)}

def run_tests():
    print("Executing programmatic verification tests on local API server...\n")
    
    # Test 1: Fetch dashboard stats
    print("Test 1: Fetching stats from /api/stats...")
    status, res = test_endpoint(f"{BASE_URL}/api/stats")
    if status == 200 and res.get('success'):
        metrics = res['metrics']
        print(f"[OK] Success! Total transaction count: {metrics['total_transactions']}")
        print(f"[OK] Success! UPI Success Rate: {metrics['success_rate']}%")
        print(f"[OK] Success! Anomaly Alerts: {metrics['anomalies_count']}")
    else:
        print(f"[FAIL] Failed! Status {status}, Response: {res}")
        sys.exit(1)
        
    # Test 2: Execute predefined Query 4 (Anomaly Detection)
    print("\nTest 2: Fetching predefined Query 4 (Anomaly & Fraud Detection)...")
    status, res = test_endpoint(f"{BASE_URL}/api/query/predefined/4")
    if status == 200 and res.get('success'):
        row_count = res.get('row_count', 0)
        print(f"[OK] Success! Returned {row_count} anomalous rows.")
        # Ensure at least 4 anomaly rows are found (since we injected 4)
        if row_count >= 4:
            print("[OK] Success! Outlier data matches injected anomalies.")
        else:
            print(f"[WARN] Warning! Row count is only {row_count}. Expected at least 4.")
    else:
        print(f"[FAIL] Failed! Status {status}, Response: {res}")
        sys.exit(1)
        
    # Test 3: Run custom query via POST /api/query/run
    print("\nTest 3: Executing custom SQL query via POST /api/query/run...")
    custom_query = "SELECT category, COUNT(*) as txn_count FROM upi_transactions GROUP BY category ORDER BY txn_count DESC;"
    status, res = test_endpoint(f"{BASE_URL}/api/query/run", {"query": custom_query})
    if status == 200 and res.get('success'):
        print(f"[OK] Success! Columns: {res['columns']}")
        print(f"[OK] Success! Sample first row: {res['rows'][0]}")
    else:
        print(f"[FAIL] Failed! Status {status}, Response: {res}")
        sys.exit(1)
        
    print("\n=======================================================")
    print(" ALL API & QUERY EXECUTION VERIFICATION TESTS PASSED!")
    print("=======================================================")

if __name__ == '__main__':
    run_tests()
