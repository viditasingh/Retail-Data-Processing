# RetailPulse — Copilot Instructions
# Retail Analytics & Loyalty Engine — Complete Build Guide

---

## PROJECT OVERVIEW

Build a retail analytics system called **RetailPulse** that:
1. Ingests and validates CSVs into SQLite via an ETL pipeline
2. Calculates loyalty points per customer
3. Segments customers using RFM logic
4. Runs predictive analytics (spend forecast, restock detection, promo sensitivity)
5. Generates a Matplotlib dashboard with 3 charts

**Language:** Python 3.x only
**Database:** SQLite3 (built into Python — no external DB needed)
**Libraries:** pandas, matplotlib, sqlite3 (stdlib), os, argparse
**No ML libraries required. No cloud. No servers. Logic-based only.**

---

## FOLDER STRUCTURE

Create exactly this structure before writing any code:

```
local/
│
├── data/
│   ├── xlsx/                  #already there
│   ├── raw/                   # already there
│   ├── cleaned/               # Clean records exported here
│   └── rejected/              # Rejected records exported here
│
├── db/
│   └── retail.db              # SQLite database (auto-created by scripts)
│
├── src/
│   ├── 01_setup_db.py         # Create all DB tables
│   ├── 02_etl_pipeline.py     # ETL: validate, load, reject
│   ├── 03_loyalty_rfm.py      # Loyalty points + RFM segmentation
│   ├── 04_predictive.py       # Predictive analytics
│   └── 05_dashboard.py        # Matplotlib dashboard
│
├── output/
│   └── *.png                  # Dashboard chart images saved here
│
├── diagrams/
│   └── er_diagram.png         # ER diagram image for GitHub
│
└── README.md
```

---

## DATABASE SCHEMA

### Connection pattern (use in ALL scripts):
```python
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "../db/retail.db")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn
```

---

### Table 1: stores
```sql
CREATE TABLE IF NOT EXISTS stores (
    store_id       TEXT PRIMARY KEY,
    store_name     TEXT NOT NULL,
    store_city     TEXT,
    store_region   TEXT,
    opening_date   TEXT
);
```

### Table 2: products
```sql
CREATE TABLE IF NOT EXISTS products (
    product_id          TEXT PRIMARY KEY,
    product_name        TEXT NOT NULL,
    product_category    TEXT,
    unit_price          REAL,
    current_stock_level INTEGER,
    restock_flag        INTEGER DEFAULT 0   -- 0=False, 1=True
);
```

### Table 3: customer_details
```sql
CREATE TABLE IF NOT EXISTS customer_details (
    customer_id            TEXT PRIMARY KEY,
    first_name             TEXT,
    loyalty_status         TEXT DEFAULT 'Bronze',   -- Bronze / Silver / Gold
    total_loyalty_points   INTEGER DEFAULT 0,
    last_purchase_date     TEXT,
    customer_phone         TEXT,
    segment_id             TEXT,                    -- HS / AR / NULL
    promotion_sensitivity  TEXT                     -- HIGH / MEDIUM / LOW
);
```

### Table 4: store_sales_header
```sql
CREATE TABLE IF NOT EXISTS store_sales_header (
    transaction_id   TEXT PRIMARY KEY,
    customer_id      TEXT,
    store_id         TEXT,
    transaction_date TEXT,
    total_amount     REAL,
    FOREIGN KEY (customer_id) REFERENCES customer_details(customer_id),
    FOREIGN KEY (store_id)    REFERENCES stores(store_id)
);
```

### Table 5: store_sales_line_items
```sql
CREATE TABLE IF NOT EXISTS store_sales_line_items (
    line_item_id      TEXT PRIMARY KEY,
    trans_id          TEXT,
    product_id        TEXT,
    promotion_id      TEXT,
    quantity          INTEGER,
    line_item_amount  REAL,
    FOREIGN KEY (trans_id)     REFERENCES store_sales_header(transaction_id),
    FOREIGN KEY (product_id)   REFERENCES products(product_id),
    FOREIGN KEY (promotion_id) REFERENCES promotion_details(promotion_id)
);
```

### Table 6: promotion_details
```sql
CREATE TABLE IF NOT EXISTS promotion_details (
    promotion_id           TEXT PRIMARY KEY,
    promotion_name         TEXT,
    start_date             TEXT,
    end_date               TEXT,
    discount_percentage    REAL,
    applicable_category    TEXT
);
```

### Table 7: loyalty_rules
```sql
CREATE TABLE IF NOT EXISTS loyalty_rules (
    rule_id               TEXT PRIMARY KEY,
    rule_name             TEXT,
    points_per_unit_spend REAL,     -- e.g. 10 points per 1000 rupees
    min_spend_threshold   REAL,     -- e.g. 2000 rupees minimum for bonus
    bonus_points          INTEGER,  -- e.g. 50 bonus points
    start_date            TEXT,
    end_date              TEXT
);
```

### Reject tables — create one for EVERY table above:
For each core table, create a mirror table named `<tablename>_rejected` with all the same columns PLUS:
```sql
reject_reason TEXT   -- human-readable reason e.g. "null customer_id"
```

Example:
```sql
CREATE TABLE IF NOT EXISTS stores_rejected (
    store_id       TEXT,
    store_name     TEXT,
    store_city     TEXT,
    store_region   TEXT,
    opening_date   TEXT,
    reject_reason  TEXT
);
-- Repeat this pattern for all 7 tables
```

---

## SCRIPT 01: setup_db.py

**Purpose:** Create all tables in SQLite if they don't exist yet.

**Logic:**
1. Connect to `db/retail.db` (create the file if it doesn't exist)
2. Execute all 14 CREATE TABLE IF NOT EXISTS statements (7 core + 7 rejected)
3. Call `conn.commit()` then `conn.close()`
4. Print "All tables created successfully"

**Run this FIRST before any other script.**

---

## SCRIPT 02: etl_pipeline.py

**Purpose:** Read each CSV, validate rows, load clean rows to DB, load bad rows to reject tables, export both to CSVs.

### Core function signature:
```python
def ingest_csv(table_name: str, csv_path: str, conn: sqlite3.Connection) -> dict:
    """
    Returns: {
        "table": table_name,
        "total": int,
        "loaded": int,
        "rejected": int
    }
    """
```

### Validation rules — apply in this order:

**Step 1 — Null check**
Define mandatory columns per table:
```python
MANDATORY_COLUMNS = {
    "stores":                 ["store_id", "store_name"],
    "products":               ["product_id", "product_name", "unit_price"],
    "customer_details":       ["customer_id", "first_name"],
    "store_sales_header":     ["transaction_id", "customer_id", "store_id", "transaction_date", "total_amount"],
    "store_sales_line_items": ["line_item_id", "trans_id", "product_id", "quantity", "line_item_amount"],
    "promotion_details":      ["promotion_id", "promotion_name"],
    "loyalty_rules":          ["rule_id", "points_per_unit_spend"],
}
```
If any mandatory column is null/NaN → reject with reason `"null <column_name>"`

**Step 2 — Negative value check**
Define numeric columns to check per table:
```python
NUMERIC_COLUMNS = {
    "products":               ["unit_price", "current_stock_level"],
    "store_sales_header":     ["total_amount"],
    "store_sales_line_items": ["quantity", "line_item_amount"],
    "loyalty_rules":          ["points_per_unit_spend", "min_spend_threshold", "bonus_points"],
}
```
If value < 0 → reject with reason `"negative value in <column_name>"`

**Step 3 — Special character stripping**
For columns: `unit_price`, `total_amount`, `line_item_amount`, `points_per_unit_spend`, `min_spend_threshold`
Strip these characters before type-casting: `$`, `₹`, `£`, `€`, `%`, `,`, whitespace
Use: `df[col] = df[col].astype(str).str.replace(r'[$₹£€%,\s]', '', regex=True)`

**Step 4 — Datatype casting**
After stripping, attempt to cast:
- `unit_price`, `total_amount`, `line_item_amount`, `discount_percentage`, all REAL columns → `pd.to_numeric(errors='coerce')`
- `opening_date`, `start_date`, `end_date`, `transaction_date`, `last_purchase_date` → `pd.to_datetime(errors='coerce')`
- If cast fails (NaT / NaN after coerce on mandatory column) → reject with reason `"invalid datatype in <column_name>"`

### Loading clean rows:
```python
df_clean.to_sql(table_name, conn, if_exists='append', index=False)
```

### Loading rejected rows:
Add a `reject_reason` column to the rejected DataFrame, then:
```python
df_rejected.to_sql(f"{table_name}_rejected", conn, if_exists='append', index=False)
```

### Exporting to CSV:
```python
df_clean.to_csv(f"data/cleaned/{table_name}_clean.csv", index=False)
df_rejected.to_csv(f"data/rejected/{table_name}_rejected.csv", index=False)
```

### Main block:
Loop through all 7 tables, call `ingest_csv()` for each, print a summary table at the end showing total/loaded/rejected counts per table.

### Incremental load support:
The function must support being called again on new CSV data without duplicating. Use:
```python
# For tables with a known PK, check for existing IDs before insert
# OR use INSERT OR IGNORE via raw SQL for duplicate PK handling
conn.execute("INSERT OR IGNORE INTO stores VALUES (?,?,?,?,?)", row)
```

---

## SCRIPT 03: loyalty_rfm.py

### PART A — Loyalty Points Calculation

**Step 1:** Read all active loyalty rules from `loyalty_rules` table.
A rule is active if today's date falls between `start_date` and `end_date` (or if dates are null, treat as always active).

**Step 2:** For each customer, calculate total spend:
```python
query = """
    SELECT customer_id, SUM(total_amount) as total_spend
    FROM store_sales_header
    GROUP BY customer_id
"""
```

**Step 3:** Apply rules:
```python
# For each rule:
points = (total_spend / 1000) * rule['points_per_unit_spend']
# If total_spend >= rule['min_spend_threshold']:
#     points += rule['bonus_points']
total_points = int(points)
```

**Step 4:** Assign loyalty tier based on total points:
```python
def get_loyalty_status(points):
    if points >= 1000:
        return 'Gold'
    elif points >= 500:
        return 'Silver'
    else:
        return 'Bronze'
```

**Step 5:** Update customer_details:
```python
conn.execute("""
    UPDATE customer_details
    SET total_loyalty_points = ?, loyalty_status = ?
    WHERE customer_id = ?
""", (total_points, status, customer_id))
```

---

### PART B — RFM Segmentation

**Step 1:** Calculate RFM for each customer:
```python
rfm_query = """
    SELECT
        customer_id,
        CAST(julianday('now') - julianday(MAX(transaction_date)) AS INTEGER) AS recency_days,
        COUNT(DISTINCT transaction_id) AS frequency,
        SUM(total_amount) AS monetary_value
    FROM store_sales_header
    GROUP BY customer_id
"""
```

**Step 2:** Save RFM to a new table `rfm_summary`:
```sql
CREATE TABLE IF NOT EXISTS rfm_summary (
    customer_id    TEXT PRIMARY KEY,
    recency_days   INTEGER,
    frequency      INTEGER,
    monetary_value REAL,
    calculated_at  TEXT
);
```
Use `INSERT OR REPLACE` to upsert.

**Step 3:** Determine segments:

- **HS (High Spender):** Top 20% of customers by `monetary_value`
  ```python
  threshold = rfm_df['monetary_value'].quantile(0.80)
  hs_customers = rfm_df[rfm_df['monetary_value'] >= threshold]['customer_id'].tolist()
  ```

- **AR (At Risk):** Customers with `recency_days > 30`
  ```python
  ar_customers = rfm_df[rfm_df['recency_days'] > 30]['customer_id'].tolist()
  ```

  Note: A customer can be both HS and AR. If both apply, tag as `HS` (HS takes priority).

**Step 4:** UPSERT segment_id back to customer_details:
```python
conn.execute("""
    UPDATE customer_details SET segment_id = ? WHERE customer_id = ?
""", (segment, customer_id))
```
Use `conn.commit()` after all updates.

---

## SCRIPT 04: predictive.py

### Prediction 1 — Next Month Spend Forecast

**Logic:**
```python
query = """
    SELECT
        customer_id,
        strftime('%Y-%m', transaction_date) AS month,
        SUM(total_amount) AS monthly_spend
    FROM store_sales_header
    GROUP BY customer_id, month
    ORDER BY customer_id, month
"""
```
For each customer, take the last 3 months of data and compute the average:
```python
predicted_spend = monthly_spend_series.tail(3).mean()
```
If the customer has fewer than 3 months of data, use whatever months are available.

Save results to a new table `customer_predictions`:
```sql
CREATE TABLE IF NOT EXISTS customer_predictions (
    customer_id           TEXT PRIMARY KEY,
    predicted_next_spend  REAL,
    months_used           INTEGER,
    predicted_at          TEXT
);
```

---

### Prediction 2 — Restock Flag (Products going out of stock)

**Logic:**
```python
# Calculate average daily sales for each product over last 7 days
query = """
    SELECT
        product_id,
        SUM(quantity) * 1.0 / 7 AS avg_daily_sales
    FROM store_sales_line_items li
    JOIN store_sales_header h ON li.trans_id = h.transaction_id
    WHERE h.transaction_date >= date('now', '-7 days')
    GROUP BY product_id
"""
```

For each product:
```python
projected_weekly_demand = avg_daily_sales * 7
if projected_weekly_demand > current_stock_level:
    restock_flag = 1   # True
else:
    restock_flag = 0   # False
```

Update products table:
```python
conn.execute("""
    UPDATE products SET restock_flag = ? WHERE product_id = ?
""", (restock_flag, product_id))
```

If a product has NO sales in the last 7 days, do not set its restock_flag (leave as-is).

---

### Prediction 3 — Promotion Sensitivity

**Logic:**
```python
# Count total purchases and promo purchases per customer
query = """
    SELECT
        h.customer_id,
        COUNT(DISTINCT h.transaction_id) AS total_purchases,
        COUNT(DISTINCT CASE WHEN li.promotion_id IS NOT NULL
                            AND li.promotion_id != ''
                            THEN h.transaction_id END) AS promo_purchases
    FROM store_sales_header h
    LEFT JOIN store_sales_line_items li ON h.transaction_id = li.trans_id
    GROUP BY h.customer_id
"""
```

Calculate response rate and classify:
```python
response_rate = promo_purchases / total_purchases   # float 0.0 to 1.0

if response_rate > 0.50:
    sensitivity = 'HIGH'
elif response_rate >= 0.20:
    sensitivity = 'MEDIUM'
else:
    sensitivity = 'LOW'
```

Update customer_details:
```python
conn.execute("""
    UPDATE customer_details
    SET promotion_sensitivity = ?
    WHERE customer_id = ?
""", (sensitivity, customer_id))
```

---

## SCRIPT 05: dashboard.py

**Purpose:** Generate 3 charts using Matplotlib and save as PNG files in `output/`

**Setup:**
```python
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd
import sqlite3

fig, axes = plt.subplots(1, 3, figsize=(18, 6))
fig.suptitle('RetailPulse — Retail Analytics Dashboard', fontsize=16, fontweight='bold')
```

---

### Chart 1 — Total Sales by Store (axes[0])

```python
query = """
    SELECT s.store_name, SUM(h.total_amount) AS total_sales
    FROM store_sales_header h
    JOIN stores s ON h.store_id = s.store_id
    GROUP BY s.store_name
    ORDER BY total_sales DESC
"""
```
- Chart type: **Vertical bar chart**
- X-axis: store_name (rotate labels 45°)
- Y-axis: total_sales (format with ₹ prefix using `mticker`)
- Title: `"Total Sales by Store"`
- Bar color: `#2E75B6`
- Add value labels on top of each bar

---

### Chart 2 — Top 10 Selling Products by Quantity (axes[1])

```python
query = """
    SELECT p.product_name, SUM(li.quantity) AS total_qty
    FROM store_sales_line_items li
    JOIN products p ON li.product_id = p.product_id
    GROUP BY p.product_name
    ORDER BY total_qty DESC
    LIMIT 10
"""
```
- Chart type: **Horizontal bar chart** (`barh`)
- Y-axis: product_name
- X-axis: total_qty
- Title: `"Top 10 Products by Quantity Sold"`
- Bar color: `#00B050`
- Invert Y-axis so highest is at top: `axes[1].invert_yaxis()`

---

### Chart 3 — Loyalty Points Distribution (axes[2])

```python
query = """
    SELECT total_loyalty_points, loyalty_status
    FROM customer_details
    WHERE total_loyalty_points IS NOT NULL
"""
```
- Chart type: **Histogram** with 20 bins
- Color by loyalty_status: Bronze=`#CD7F32`, Silver=`#C0C0C0`, Gold=`#FFD700`
- Plot 3 separate overlapping histograms, one per tier, with `alpha=0.6`
- Add legend showing Bronze / Silver / Gold
- Title: `"Loyalty Points Distribution"`
- X-axis: `"Loyalty Points"`, Y-axis: `"Number of Customers"`

---

### Saving:
```python
plt.tight_layout()
plt.savefig("output/dashboard.png", dpi=150, bbox_inches='tight')
plt.show()
print("Dashboard saved to output/dashboard.png")
```

Also save each chart individually:
```python
# After creating each axes, also save standalone versions:
# output/chart1_sales_by_store.png
# output/chart2_top_products.png
# output/chart3_loyalty_distribution.png
```

---

## EXECUTION ORDER

Run scripts in this exact order:

```bash
# Step 0: Convert xlsx to csv (if data is in xlsx format)
python src/00_xlsx_to_csv.py

# Step 1: Create database tables
python src/01_setup_db.py

# Step 2: Run ETL pipeline
python src/02_etl_pipeline.py

# Step 3: Calculate loyalty points and RFM segmentation
python src/03_loyalty_rfm.py

# Step 4: Run predictive analytics
python src/04_predictive.py

# Step 5: Generate dashboard
python src/05_dashboard.py
```

---

## ERROR HANDLING RULES

Apply these rules across ALL scripts:

1. **Never crash on a single bad row** — catch exceptions per row, mark as rejected, continue
2. **Always use try/except around DB connections** — close connections in `finally` blocks
3. **Always check if a file exists before reading** — print a clear error and skip if missing
4. **Use `conn.commit()` after every batch of writes** — never leave transactions open
5. **Print progress messages** — e.g. `"Processing stores.csv... 150 rows loaded, 3 rejected"`

---

## IMPORTANT COLUMN NAME NOTES

- In `store_sales_header`, the primary key column is `transaction_id`
- In `store_sales_line_items`, the FK referencing the header is `trans_id` (NOT `transaction_id`)
- `restock_flag` in products is stored as INTEGER (0 or 1) in SQLite, not BOOLEAN
- `promotion_id` in `store_sales_line_items` may be NULL or empty string — both mean no promotion applied
- `loyalty_status` values must be exactly: `'Bronze'`, `'Silver'`, `'Gold'` (capital first letter)
- `segment_id` values must be exactly: `'HS'`, `'AR'` (uppercase)
- `promotion_sensitivity` values must be exactly: `'HIGH'`, `'MEDIUM'`, `'LOW'` (uppercase)

---

## README.md CONTENT

The README must include:
1. Project title and one-line description
2. Tech stack list
3. Folder structure (copy from above)
4. Setup instructions: `pip install pandas matplotlib openpyxl`
5. How to run (copy execution order from above)
6. Brief description of each script
7. Screenshot of dashboard (embed `output/dashboard.png`)
8. ER diagram image (embed `diagrams/er_diagram.png`)

---

## JUDGING CRITERIA MAPPING

| Criteria | Points | Which scripts address it |
|---|---|---|
| Data Modeling & ER Design | 15 | 01_setup_db.py + er_diagram |
| ETL & Data Quality Handling | 20 | 02_etl_pipeline.py |
| Loyalty & Segmentation Logic | 15 | 03_loyalty_rfm.py |
| Predictive Analytics | 20 | 04_predictive.py |
| Conceptual Clarity | 15 | README + diagrams |
| Code Quality & Documentation | 10 | All scripts — comments + docstrings |
| Innovation / Extra Insight | 5 | Bonus chart: At-Risk customers per store |

**For the bonus 5 points**, add a 4th chart to the dashboard:
```python
# Chart 4: Count of At-Risk (AR) customers per store
query = """
    SELECT s.store_name, COUNT(DISTINCT h.customer_id) AS at_risk_count
    FROM store_sales_header h
    JOIN stores s ON h.store_id = s.store_id
    JOIN customer_details c ON h.customer_id = c.customer_id
    WHERE c.segment_id = 'AR'
    GROUP BY s.store_name
    ORDER BY at_risk_count DESC
"""
```

---
