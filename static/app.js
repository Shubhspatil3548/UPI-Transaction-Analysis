/* static/app.js */

// Global App State
const state = {
    activeTab: 'dashboard',
    activeQueryId: '1',
    categoryChart: null,
    statusChart: null
};

// Predefined Queries Content & Metadata
const queriesMetadata = {
    "1": {
        title: "Monthly Transaction Volume and Value",
        sqliteCode: `SELECT
    strftime('%Y-%m-01', transaction_date) AS month,
    transaction_type,
    COUNT(*) AS transaction_count,
    ROUND(SUM(amount), 2) AS total_amount,
    ROUND(AVG(amount), 2) AS avg_transaction_value,
    COUNT(DISTINCT date(transaction_date)) AS active_days
FROM upi_transactions
WHERE status = 'success'
GROUP BY strftime('%Y-%m-01', transaction_date), transaction_type
ORDER BY month, transaction_type;`,
        postgresCode: `SELECT
    DATE_TRUNC('month', transaction_date) AS month,
    transaction_type,
    COUNT(*) AS transaction_count,
    ROUND(SUM(amount), 2) AS total_amount,
    ROUND(AVG(amount), 2) AS avg_transaction_value,
    COUNT(DISTINCT DATE(transaction_date)) AS active_days
FROM upi_transactions
WHERE status = 'success'
GROUP BY DATE_TRUNC('month', transaction_date), transaction_type
ORDER BY month, transaction_type;`,
        teaching: "This query teaches how to aggregate time-series data using date truncating, filtering by operational statuses, and executing distinct counts on transactional active days. It calculates crucial fintech benchmarks like Average Ticket Size (AOV) and transaction frequency.",
        nuances: "SQLite doesn't support <code>DATE_TRUNC</code> or <code>DATE()</code> casts directly like PostgreSQL. Instead, we use SQLite's <code>strftime('%Y-%m-01', transaction_date)</code> to normalize dates to the start of the month, and the <code>date()</code> function to verify unique days.",
        tips: "Fintech interviewers look for a clear understanding of growth metrics. Rising transaction count alongside a falling Average Order Value (AOV) indicates high-frequency micro-payments (e.g., scanning local tea stall QR codes). Active days per month measures sticky user retention."
    },
    "2": {
        title: "Merchant Category Quartiles (NTILE)",
        sqliteCode: `SELECT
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
ORDER BY category, total_transaction_value DESC;`,
        postgresCode: `SELECT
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
ORDER BY category, total_transaction_value DESC;`,
        teaching: "This query teaches window function partitioning combined with the <code>NTILE(N)</code> ranking function. It partitions merchants by their business vertical and ranks them into 4 equal-sized buckets (quartiles) based on transaction volume.",
        nuances: "The query works identically across SQLite (3.25+) and PostgreSQL. The window partition must be applied on the grouped aggregate <code>SUM(amount)</code>, which executes after the base <code>GROUP BY</code> resolves.",
        tips: "Fintech companies segment merchants into commercial tiers (Bronze, Silver, Gold, Platinum) to run business operations. Quartile 1 represents your high-value merchant network. You can pitch this tier custom credit lines (merchant lending) or offer lower gateway fees to keep them from churn."
    },
    "3": {
        title: "Running Balance Ledger Verification",
        sqliteCode: `SELECT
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
ORDER BY transaction_date, transaction_id;`,
        postgresCode: `SELECT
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
ORDER BY transaction_date, transaction_id;`,
        teaching: "This query teaches how to compute a running sum (ledger) chronologically by using conditional arithmetic (<code>CASE WHEN</code>) inside a window function frame: <code>ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW</code>.",
        nuances: "This cumulative running total requires an explicit sort order inside the window (<code>ORDER BY transaction_date, transaction_id</code>) to ensure transaction sequence stability. In the user's actual statement, the calculated running balance differs from the reported balance by a constant offset of exactly <strong>₹5,787.23</strong>, representing the opening balance of the account.",
        tips: "Reconciliation is the backbone of fintech. In a double-entry ledger, comparing running transaction sums against reported balances isolates the opening balance offset. If the calculated offset drifts on any row, it alerts developers to transaction gaps or data drop-offs."
    },
    "4": {
        title: "Anomaly Detection (Outliers > 2 Standard Deviations)",
        sqliteCode: `WITH merchant_stats AS (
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
ORDER BY t.amount DESC;`,
        postgresCode: `WITH merchant_stats AS (
    SELECT
        merchant_name,
        AVG(amount) AS avg_amount,
        STDDEV(amount) AS stddev_amount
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
ORDER BY t.amount DESC;`,
        teaching: "This query teaches statistical risk scoring. It computes the mean and sample standard deviation of transaction values for each merchant via a CTE, and checks if individual transaction amounts deviate significantly from these patterns.",
        nuances: "SQLite doesn't feature a native Standard Deviation function. To bypass this, our Python backend registers a custom mathematical aggregator class called <code>stddev</code>. In production environments like PostgreSQL, <code>STDDEV()</code> is standard.",
        tips: "Real-time risk scoring and fraud prevention are vital in payment apps. Transactions exceeding 2 Standard Deviations represent outliers. If a user scans a local grocery QR code (historical average ₹200) and attempts a ₹5,000 transaction, the risk engine intercepts it, prompting for a UPI PIN retry or security challenge."
    },
    "5": {
        title: "Transaction Velocity (Duplicate/Split Fraud Detection)",
        sqliteCode: `SELECT 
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
  AND t1.transaction_type = 'debit';`,
        postgresCode: `SELECT 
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
    AND t2.transaction_date = t1.transaction_date -- usually check timestamps within N minutes
    AND t2.transaction_id > t1.transaction_id
WHERE t1.status = 'success'
  AND t2.status = 'success'
  AND t1.transaction_type = 'debit';`,
        teaching: "This query teaches self-joining tables (joining a table on itself) to find identical sequential records. It isolates adjacent duplicates based on merchant, amount, category, type, and incrementing IDs.",
        nuances: "This local version joins on <code>t2.transaction_id = t1.transaction_id + 1</code>. In production environments containing timestamps, you would join on account parameters and use time differences like <code>t2.transaction_date = t1.transaction_date AND t2.created_at - t1.created_at < INTERVAL '5 minutes'</code>.",
        tips: "Double-tap payments or retail network API errors lead to double charges. High velocity checks identify duplicate transactions within a short timeframe. Payment switch architectures block subsequent identical calls to safeguard user funds."
    },
    "6": {
        title: "Merchant error rate and failure ratios",
        sqliteCode: `SELECT 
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
ORDER BY failure_rate_percentage DESC;`,
        postgresCode: `SELECT 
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
ORDER BY failure_rate_percentage DESC;`,
        teaching: "This query teaches conditional aggregates inside SQL using <code>SUM(CASE WHEN...)</code> to calculate percentage ratios across grouped categories and merchant networks.",
        nuances: "Standard SQL compatible. The multiplication by <code>100.0</code> is required in some SQL engines to convert integer ratios into decimal float percentages.",
        tips: "Fintech aggregators (Paytm, PhonePe) rely on merchant gateway success. If a merchant's error rate spikes, transactions are automatically rerouted to alternative banking partners (e.g. ICICI to HDFC API switches) to preserve high checkout success."
    }
};

// Initialize Application
document.addEventListener('DOMContentLoaded', () => {
    setupDateTime();
    setupNavigation();
    setupDashboard();
    setupSandbox();
    setupInterviewQueries();
});

// Update Header System Date
function setupDateTime() {
    const timeEl = document.getElementById('date-time');
    if (timeEl) {
        const options = { year: 'numeric', month: 'short', day: 'numeric' };
        timeEl.innerText = new Date().toLocaleDateString('en-US', options);
    }
}

// Tab Router Navigation
function setupNavigation() {
    const navButtons = document.querySelectorAll('.nav-btn');
    const tabPanes = document.querySelectorAll('.tab-pane');
    
    const titles = {
        'dashboard': 'Executive Dashboard',
        'sandbox': 'Custom SQL Sandbox',
        'interview': 'Fintech Interview Queries'
    };
    
    const descriptions = {
        'dashboard': 'UPI real-time performance indicators and category allocations.',
        'sandbox': 'Write and execute custom SQLite queries against the transactional ledger database.',
        'interview': 'Advanced SQL interview queries explaining windowing, statistical averages, and optimization.'
    };

    navButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const targetTab = btn.getAttribute('data-tab');
            state.activeTab = targetTab;
            
            // Toggle active classes
            navButtons.forEach(b => b.classList.remove('active'));
            tabPanes.forEach(t => t.classList.remove('active'));
            
            btn.classList.add('active');
            document.getElementById(targetTab).classList.add('active');
            
            // Update Headers
            document.getElementById('current-tab-title').innerText = titles[targetTab];
            document.getElementById('current-tab-desc').innerText = descriptions[targetTab];
            
            // Tab Specific Load triggers
            if (targetTab === 'dashboard') {
                loadDashboardStats();
            }
        });
    });
}

// Dashboard Controller
function setupDashboard() {
    loadDashboardStats();
    
    const reloadBtn = document.getElementById('btn-load-ledger');
    if (reloadBtn) {
        reloadBtn.addEventListener('click', loadDashboardLedger);
    }
}

async function loadDashboardStats() {
    try {
        const response = await fetch('/api/stats');
        const data = await response.json();
        
        if (data.success) {
            // Update KPI cards
            document.getElementById('kpi-volume').innerText = `₹${data.metrics.total_debit_volume.toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
            document.getElementById('kpi-transactions').innerText = data.metrics.total_transactions.toLocaleString('en-IN');
            document.getElementById('kpi-rate').innerText = `${data.metrics.success_rate}%`;
            document.getElementById('kpi-ticket').innerText = `₹${data.metrics.avg_debit_value.toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
            document.getElementById('kpi-anomalies').innerText = data.metrics.anomalies_count;
            
            // Draw Category Doughnut Chart
            renderCategoryChart(data.categories);
            
            // Load and draw trends chart
            loadTrendsChart();
            
            // Load transaction ledger list
            loadDashboardLedger();
        }
    } catch (err) {
        console.error("Error loading dashboard metrics:", err);
    }
}

function renderCategoryChart(categories) {
    const ctx = document.getElementById('categoryChart').getContext('2d');
    
    // Destroy existing chart to prevent rendering overlays on reload
    if (state.categoryChart) {
        state.categoryChart.destroy();
    }
    
    const labels = categories.map(c => c.category);
    const amounts = categories.map(c => c.amount);
    
    state.categoryChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: amounts,
                backgroundColor: [
                    'rgba(139, 92, 246, 0.7)',  // Violet
                    'rgba(6, 182, 212, 0.7)',   // Cyan
                    'rgba(245, 158, 11, 0.7)',   // Orange
                    'rgba(16, 185, 129, 0.7)',   // Green
                    'rgba(59, 130, 246, 0.7)',   // Blue
                    'rgba(236, 72, 153, 0.7)',   // Pink
                    'rgba(107, 114, 128, 0.7)'   // Grey
                ],
                borderColor: '#0F111A',
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'right',
                    labels: {
                        color: '#9CA3AF',
                        font: { family: 'Inter', size: 12 }
                    }
                }
            }
        }
    });
}

async function loadTrendsChart() {
    try {
        // Query monthly transaction statistics from database directly using the query runner API
        const sqlQuery = `
            SELECT 
                strftime('%Y-%m', transaction_date) as month,
                SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) as success_cnt,
                SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed_cnt
            FROM upi_transactions
            GROUP BY month
            ORDER BY month;
        `;
        
        const response = await fetch('/api/query/run', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query: sqlQuery })
        });
        
        const result = await response.json();
        
        if (result.success) {
            const ctx = document.getElementById('statusChart').getContext('2d');
            if (state.statusChart) {
                state.statusChart.destroy();
            }
            
            const months = result.rows.map(r => r[0]);
            const successCounts = result.rows.map(r => r[1]);
            const failedCounts = result.rows.map(r => r[2]);
            
            state.statusChart = new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: months,
                    datasets: [
                        {
                            label: 'Success',
                            data: successCounts,
                            backgroundColor: 'rgba(16, 185, 129, 0.65)',
                            borderColor: 'rgba(16, 185, 129, 0.8)',
                            borderWidth: 1
                        },
                        {
                            label: 'Failed',
                            data: failedCounts,
                            backgroundColor: 'rgba(239, 68, 68, 0.65)',
                            borderColor: 'rgba(239, 68, 68, 0.8)',
                            borderWidth: 1
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        x: {
                            stacked: true,
                            grid: { color: 'rgba(255, 255, 255, 0.03)' },
                            ticks: { color: '#9CA3AF' }
                        },
                        y: {
                            stacked: true,
                            grid: { color: 'rgba(255, 255, 255, 0.03)' },
                            ticks: { color: '#9CA3AF' }
                        }
                    },
                    plugins: {
                        legend: {
                            labels: { color: '#9CA3AF' }
                        }
                    }
                }
            });
        }
    } catch (err) {
        console.error("Error drawing trend charts:", err);
    }
}

async function loadDashboardLedger() {
    const tableBody = document.querySelector('#ledger-table tbody');
    tableBody.innerHTML = `<tr><td colspan="9" class="no-data">Fetching records...</td></tr>`;
    
    try {
        const sql = "SELECT transaction_id, transaction_date, merchant_name, category, transaction_type, amount, balance, reference_no, status FROM upi_transactions ORDER BY transaction_date DESC, transaction_id DESC LIMIT 100;";
        const response = await fetch('/api/query/run', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query: sql })
        });
        const data = await response.json();
        
        if (data.success && data.rows.length > 0) {
            tableBody.innerHTML = '';
            data.rows.forEach(row => {
                const tr = document.createElement('tr');
                
                const typeClass = row[4] === 'credit' ? 'credit' : 'debit';
                const statusClass = row[8];
                const amtPrefix = row[4] === 'credit' ? '+' : '-';
                
                tr.innerHTML = `
                    <td>${row[0]}</td>
                    <td>${row[1]}</td>
                    <td><strong>${row[2]}</strong></td>
                    <td>${row[3]}</td>
                    <td><span class="type-badge ${typeClass}">${row[4]}</span></td>
                    <td class="type-badge ${typeClass}">${amtPrefix}₹${parseFloat(row[5]).toFixed(2)}</td>
                    <td>₹${parseFloat(row[6]).toFixed(2)}</td>
                    <td class="fira-code" style="font-size: 11px;">${row[7]}</td>
                    <td><span class="status-badge ${statusClass}">${row[8]}</span></td>
                `;
                tableBody.appendChild(tr);
            });
        } else {
            tableBody.innerHTML = `<tr><td colspan="9" class="no-data">No successful ledger records found. Check DB populator.</td></tr>`;
        }
    } catch (err) {
        tableBody.innerHTML = `<tr><td colspan="9" class="no-data" style="color: var(--failed)">Error connecting to server.</td></tr>`;
    }
}

// SQL Custom Playground controller
function setupSandbox() {
    const editor = document.getElementById('sql-editor');
    const runBtn = document.getElementById('btn-run-query');
    const errorBanner = document.getElementById('query-error');
    const timeEl = document.getElementById('execution-time');
    const countEl = document.getElementById('row-count');
    const resultsContainer = document.getElementById('results-table-container');
    const resultsTable = document.getElementById('results-table');

    // Load template click events
    document.querySelectorAll('.tmpl-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            editor.value = btn.getAttribute('data-sql');
            editor.focus();
        });
    });

    // Run query trigger
    const executeCode = async () => {
        const queryText = editor.value.trim();
        if (!queryText) return;

        runBtn.disabled = true;
        runBtn.innerHTML = `Running...`;
        errorBanner.classList.add('hidden');

        try {
            const response = await fetch('/api/query/run', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query: queryText })
            });
            const data = await response.json();
            
            timeEl.innerText = `${data.execution_time_ms.toFixed(1)} ms`;
            countEl.innerText = `${data.row_count} rows`;

            if (data.success) {
                renderTableResults(resultsTable, data.columns, data.rows);
            } else {
                errorBanner.innerText = `Database Error: ${data.error}`;
                errorBanner.classList.remove('hidden');
                // Clear table
                resultsTable.innerHTML = `<thead><tr><th>Status</th></tr></thead><tbody><tr><td class="no-data" style="color: var(--failed)">Execution failed due to SQL error.</td></tr></tbody>`;
            }
        } catch (err) {
            errorBanner.innerText = `Server communication failure. Make sure python app.py is active.`;
            errorBanner.classList.remove('hidden');
        } finally {
            runBtn.disabled = false;
            runBtn.innerHTML = `<svg viewBox="0 0 24 24" width="16" height="16" stroke="currentColor" stroke-width="2.5" fill="none" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg> Run Code (Ctrl+Enter)`;
        }
    };

    runBtn.addEventListener('click', executeCode);

    // Keyboard Shortcut (Ctrl+Enter)
    editor.addEventListener('keydown', (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
            e.preventDefault();
            executeCode();
        }
    });

    // Populate initial text
    editor.value = "SELECT * FROM upi_transactions LIMIT 10;";
}

function renderTableResults(tableElement, columns, rows) {
    if (!columns || columns.length === 0) {
        tableElement.innerHTML = `<thead><tr><th>Status</th></tr></thead><tbody><tr><td class="no-data">Query returned no schemas.</td></tr></tbody>`;
        return;
    }

    // Build Header
    let headHtml = '<thead><tr>';
    columns.forEach(col => {
        headHtml += `<th>${col}</th>`;
    });
    headHtml += '</tr></thead>';

    // Build Rows
    let bodyHtml = '<tbody>';
    if (rows && rows.length > 0) {
        rows.forEach(row => {
            bodyHtml += 'tr';
            let rowHtml = '<tr>';
            row.forEach(val => {
                let cellVal = val;
                if (val === null) {
                    cellVal = '<span style="color: var(--text-muted); font-style: italic;">NULL</span>';
                } else if (typeof val === 'number' && !Number.isInteger(val)) {
                    cellVal = val.toFixed(2);
                }
                
                // Format transaction status coloring
                if (val === 'success' || val === 'credit') {
                    rowHtml += `<td><span class="status-badge success">${cellVal}</span></td>`;
                } else if (val === 'failed' || val === 'debit') {
                    rowHtml += `<td><span class="status-badge failed">${cellVal}</span></td>`;
                } else if (val === 'pending') {
                    rowHtml += `<td><span class="status-badge pending">${cellVal}</span></td>`;
                } else {
                    rowHtml += `<td>${cellVal}</td>`;
                }
            });
            rowHtml += '</tr>';
            bodyHtml += rowHtml;
        });
    } else {
        bodyHtml += `<tr><td colspan="${columns.length}" class="no-data">No rows returned by this query statement.</td></tr>`;
    }
    bodyHtml += '</tbody>';

    tableElement.innerHTML = headHtml + bodyHtml;
}

// Fintech Interview Queries controller
function setupInterviewQueries() {
    const qButtons = document.querySelectorAll('.q-select-btn');
    const runPredBtn = document.getElementById('btn-run-predefined');
    const predResultsTable = document.getElementById('details-results-table');
    const sandboxLoadBtn = document.getElementById('btn-load-sandbox');

    // Function to load query details into DOM
    const loadQueryDetails = (qid) => {
        state.activeQueryId = qid;
        const meta = queriesMetadata[qid];
        
        document.getElementById('details-q-badge').innerText = `Query 0${qid}`;
        document.getElementById('details-title').innerText = meta.title;
        document.getElementById('details-code-sqlite').innerText = meta.sqliteCode;
        document.getElementById('details-code-postgres').innerText = meta.postgresCode;
        
        document.getElementById('details-teaching').innerHTML = meta.teaching;
        document.getElementById('details-nuances').innerHTML = meta.nuances;
        document.getElementById('details-tips').innerHTML = meta.tips;
        
        // Reset results area
        predResultsTable.innerHTML = `<thead><tr><th>Execute Predefined Query above to fetch results</th></tr></thead><tbody><tr><td class="no-data">No data loaded yet.</td></tr></tbody>`;
    };

    // Tab buttons selector click handler
    qButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            qButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            const qid = btn.getAttribute('data-qid');
            loadQueryDetails(qid);
        });
    });

    // Run Predefined query button click
    runPredBtn.addEventListener('click', async () => {
        runPredBtn.disabled = true;
        runPredBtn.innerText = "Executing...";
        
        try {
            const response = await fetch(`/api/query/predefined/${state.activeQueryId}`);
            const data = await response.json();
            
            if (data.success) {
                renderTableResults(predResultsTable, data.columns, data.rows);
            } else {
                predResultsTable.innerHTML = `<thead><tr><th>Execution Error</th></tr></thead><tbody><tr><td class="no-data" style="color: var(--failed)">Error: ${data.error}</td></tr></tbody>`;
            }
        } catch (err) {
            predResultsTable.innerHTML = `<thead><tr><th>Connection Error</th></tr></thead><tbody><tr><td class="no-data" style="color: var(--failed)">Could not reach the database server.</td></tr></tbody>`;
        } finally {
            runPredBtn.disabled = false;
            runPredBtn.innerText = "Execute Predefined Query";
        }
    });

    // Load sandbox click handler (copies query to Editor sandbox and moves to sandbox view tab)
    sandboxLoadBtn.addEventListener('click', () => {
        const meta = queriesMetadata[state.activeQueryId];
        document.getElementById('sql-editor').value = meta.sqliteCode;
        
        // Emulate navigation click
        document.querySelector('.nav-btn[data-tab="sandbox"]').click();
        
        // Automatically scroll up to editor
        document.getElementById('sql-editor').focus();
    });

    // Load first query details initially
    loadQueryDetails("1");
}
