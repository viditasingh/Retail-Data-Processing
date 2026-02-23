"""
RetailPulse — Data Profiler
Run this FIRST before writing any ETL code.
Place all your CSVs in the same folder as this script, or update CSV_FOLDER below.

Usage:
    python data_profiler.py
"""

import pandas as pd
import os

# ── CONFIG ────────────────────────────────────────────────────
CSV_FOLDER = "./data/raw"

EXPECTED_TABLES = {
    "stores":                  ["store_id", "store_name", "store_city", "store_region", "opening_date"],
    "products":                ["product_id", "product_name", "product_category", "unit_price", "current_stock_level", "restock_flag"],
    "customer_details":        ["customer_id", "first_name", "loyalty_status", "total_loyalty_points", "last_purchase_date", "customer_phone", "segment_id", "promotion_sensitivity"],
    "store_sales_header":      ["transaction_id", "customer_id", "store_id", "transaction_date", "total_amount"],
    "store_sales_line_items":  ["line_item_id", "transaction_id", "product_id", "promotion_id", "quantity", "line_item_amount"],
    "promotion_details":       ["promotion_id", "promotion_name", "start_date", "end_date", "discount_percentage", "applicable_category"],
    "loyalty_rules":           ["rule_id", "rule_name", "points_per_unit_spend", "min_spend_threshold", "bonus_points", "start_date", "end_date"],
}

NUMERIC_COLUMNS = {
    "products":               ["unit_price", "current_stock_level"],
    "store_sales_header":     ["total_amount"],
    "store_sales_line_items": ["quantity", "line_item_amount"],
    "loyalty_rules":          ["points_per_unit_spend", "min_spend_threshold", "bonus_points"],
}

SPECIAL_CHAR_CHECK = ["unit_price", "total_amount", "line_item_amount", "points_per_unit_spend", "min_spend_threshold"]

# ── HELPERS ───────────────────────────────────────────────────
SEP = "=" * 70

def section(title):
    print(f"\n{SEP}")
    print(f"  {title}")
    print(SEP)

def subsection(title):
    print(f"\n  ── {title}")

# ── STEP 1: Check which CSVs exist ────────────────────────────
section("STEP 1: CSV FILE CHECK")

found, missing = [], []
for table in EXPECTED_TABLES:
    path = os.path.join(CSV_FOLDER, f"{table}.csv")
    if os.path.exists(path):
        size = os.path.getsize(path) / 1024
        print(f"  ✅  {table}.csv  ({size:.1f} KB)")
        found.append(table)
    else:
        print(f"  ❌  {table}.csv  — NOT FOUND")
        missing.append(table)

print(f"\n  Found: {len(found)}/7   Missing: {len(missing)}/7")
if missing:
    print(f"\n  ⚠️  Missing tables: {missing}")
    print("  You will need to handle these before ETL begins!\n")

# ── STEP 2: Profile each found CSV ────────────────────────────
dataframes = {}

for table in found:
    path = os.path.join(CSV_FOLDER, f"{table}.csv")
    df = pd.read_csv(path)
    dataframes[table] = df

    section(f"TABLE: {table}  ({len(df)} rows × {len(df.columns)} cols)")

    # --- Basic shape & columns
    subsection("Columns & Data Types")
    for col in df.columns:
        print(f"      {col:<35} {str(df[col].dtype):<15}")

    # --- Missing columns check
    expected_cols = EXPECTED_TABLES[table]
    missing_cols = [c for c in expected_cols if c not in df.columns]
    extra_cols   = [c for c in df.columns if c not in expected_cols]
    if missing_cols:
        print(f"\n  ⚠️  MISSING EXPECTED COLUMNS : {missing_cols}")
    if extra_cols:
        print(f"  ℹ️  EXTRA COLUMNS (unexpected): {extra_cols}")

    # --- Null / missing values
    subsection("Null / Missing Values")
    null_counts = df.isnull().sum()
    has_nulls = False
    for col, count in null_counts.items():
        if count > 0:
            pct = (count / len(df)) * 100
            print(f"      ⚠️  {col:<35} {count} nulls  ({pct:.1f}%)")
            has_nulls = True
    if not has_nulls:
        print("      ✅  No nulls found")

    # --- Duplicate rows
    dupes = df.duplicated().sum()
    subsection("Duplicate Rows")
    if dupes > 0:
        print(f"      ⚠️  {dupes} duplicate rows found")
    else:
        print("      ✅  No duplicate rows")

    # --- Negative values in numeric columns
    if table in NUMERIC_COLUMNS:
        subsection("Negative Value Check")
        any_neg = False
        for col in NUMERIC_COLUMNS[table]:
            if col in df.columns:
                try:
                    numeric_series = pd.to_numeric(
                        df[col].astype(str).str.replace(r'[^\d.\-]', '', regex=True),
                        errors='coerce'
                    )
                    neg_count = (numeric_series < 0).sum()
                    if neg_count > 0:
                        print(f"      ⚠️  {col:<35} {neg_count} negative values")
                        any_neg = True
                except Exception:
                    pass
        if not any_neg:
            print("      ✅  No negative values")

    # --- Special characters in amount/price fields
    subsection("Special Character Check (in numeric fields)")
    any_special = False
    for col in df.columns:
        if col in SPECIAL_CHAR_CHECK:
            mask = df[col].astype(str).str.contains(r'[$%,₹£€\s]', regex=True, na=False)
            count = mask.sum()
            if count > 0:
                examples = df.loc[mask, col].head(3).tolist()
                print(f"      ⚠️  {col:<35} {count} rows with special chars. e.g. {examples}")
                any_special = True
    if not any_special:
        print("      ✅  No special characters detected")

    # --- Invalid datatype sniff (date columns)
    subsection("Date Column Validity")
    date_cols = [c for c in df.columns if 'date' in c.lower()]
    if date_cols:
        for col in date_cols:
            parsed = pd.to_datetime(df[col], errors='coerce')
            bad_count = parsed.isnull().sum() - df[col].isnull().sum()
            if bad_count > 0:
                print(f"      ⚠️  {col:<35} {bad_count} unparseable date values")
            else:
                print(f"      ✅  {col:<35} all dates valid")
    else:
        print("      ℹ️  No date columns found")

    # --- Quick stats for numeric columns
    subsection("Quick Stats (numeric columns)")
    num_df = df.select_dtypes(include='number')
    if not num_df.empty:
        print(num_df.describe().round(2).to_string(max_cols=6))
    else:
        print("      ℹ️  No purely numeric columns (may contain special chars — check above)")

# ── STEP 3: Cross-table FK sanity checks ──────────────────────
section("STEP 3: FOREIGN KEY INTEGRITY CHECKS")

def fk_check(child_table, child_col, parent_table, parent_col):
    if child_table not in dataframes or parent_table not in dataframes:
        print(f"  ⚠️  Skipping {child_table}.{child_col} → {parent_table}.{parent_col} (table not loaded)")
        return
    child_df  = dataframes[child_table]
    parent_df = dataframes[parent_table]
    if child_col not in child_df.columns or parent_col not in parent_df.columns:
        print(f"  ⚠️  Skipping — column missing in one of the tables")
        return
    child_vals  = set(child_df[child_col].dropna().astype(str))
    parent_vals = set(parent_df[parent_col].dropna().astype(str))
    orphans     = child_vals - parent_vals
    if orphans:
        print(f"  ⚠️  {child_table}.{child_col} → {parent_table}.{parent_col} : {len(orphans)} orphan IDs found")
        print(f"       e.g. {list(orphans)[:5]}")
    else:
        print(f"  ✅  {child_table}.{child_col} → {parent_table}.{parent_col} : OK")

fk_check("store_sales_header",     "customer_id",   "customer_details",   "customer_id")
fk_check("store_sales_header",     "store_id",      "stores",             "store_id")
fk_check("store_sales_line_items", "trans_id",       "store_sales_header", "transaction_id")
fk_check("store_sales_line_items", "product_id",     "products",           "product_id")
fk_check("store_sales_line_items", "promotion_id",   "promotion_details",  "promotion_id")

# ── STEP 4: Summary ───────────────────────────────────────────
section("STEP 4: SUMMARY — THINGS TO FIX IN ETL")

print("""
  Go through the warnings above and note:

  1. Which columns have NULLS?         → Add null-check in ETL for those columns
  2. Which columns have NEGATIVES?     → Add negative-check for those columns
  3. Which columns have SPECIAL CHARS? → Add strip logic (remove $, ₹, %, commas)
  4. Which dates are invalid?          → Add date parse + reject logic
  5. Any ORPHAN FK values?             → Decide: reject the row or set FK to NULL
  6. Any MISSING CSV files?            → Handle before Milestone 2 begins
  7. Any EXTRA / MISSING columns?      → Update EXPECTED_TABLES dict above

  Feed these findings directly into your 02_etl_pipeline.py validation rules!
""")

print(SEP)
print("  Profiling complete.")
print(SEP)