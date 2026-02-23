"""
RetailPulse — Batch XLSX to CSV Converter
Converts every .xlsx file in a folder into individual .csv files.

Usage:
    python xlsx_to_csv.py                          # uses default folders below
    python xlsx_to_csv.py --input ./my_xlsx --output ./my_csvs
    python xlsx_to_csv.py --input ./data/raw       # output defaults to same folder

Options:
    --input   Folder containing .xlsx files  (default: ./data/xlsx)
    --output  Folder to save .csv files      (default: ./data/raw)
    --sheet   Sheet name or index to export  (default: first sheet)
              Use --sheet all  to export EVERY sheet as separate CSVs
"""

import pandas as pd
import os
import sys
import argparse

# ── CONFIG DEFAULTS ───────────────────────────────────────────
DEFAULT_INPUT_FOLDER  = "./data/xlsx"
DEFAULT_OUTPUT_FOLDER = "./data/raw"

# ── HELPERS ───────────────────────────────────────────────────
SEP = "=" * 65

def section(title):
    print(f"\n{SEP}")
    print(f"  {title}")
    print(SEP)

def get_sheet(xlsx_path, sheet):
    """Load a specific sheet or first sheet from an xlsx file."""
    xl = pd.ExcelFile(xlsx_path)
    available_sheets = xl.sheet_names

    if sheet == "all":
        return {name: xl.parse(name) for name in available_sheets}, available_sheets

    # Try by name first, then by index
    if sheet in available_sheets:
        return {sheet: xl.parse(sheet)}, [sheet]

    try:
        idx = int(sheet)
        name = available_sheets[idx]
        return {name: xl.parse(name)}, [name]
    except (ValueError, IndexError):
        print(f"      ⚠️  Sheet '{sheet}' not found. Available: {available_sheets}")
        print(f"      ℹ️  Defaulting to first sheet: '{available_sheets[0]}'")
        return {available_sheets[0]: xl.parse(available_sheets[0])}, [available_sheets[0]]

# ── MAIN ──────────────────────────────────────────────────────
def convert_all(input_folder, output_folder, sheet):

    # Validate input folder
    if not os.path.exists(input_folder):
        print(f"\n  ❌  Input folder not found: {input_folder}")
        print("  Create the folder and place your .xlsx files inside it.")
        sys.exit(1)

    # Create output folder if needed
    os.makedirs(output_folder, exist_ok=True)

    # Find all xlsx files
    xlsx_files = [f for f in os.listdir(input_folder) if f.lower().endswith(".xlsx")]

    if not xlsx_files:
        print(f"\n  ❌  No .xlsx files found in: {input_folder}")
        sys.exit(1)

    section(f"BATCH XLSX → CSV CONVERTER")
    print(f"  Input  folder : {os.path.abspath(input_folder)}")
    print(f"  Output folder : {os.path.abspath(output_folder)}")
    print(f"  Sheet setting : {sheet}")
    print(f"  Files found   : {len(xlsx_files)}")

    success, failed = [], []

    for filename in sorted(xlsx_files):
        xlsx_path = os.path.join(input_folder, filename)
        base_name = os.path.splitext(filename)[0]  # filename without .xlsx

        print(f"\n  📄  {filename}")

        try:
            sheets_dict, sheet_names = get_sheet(xlsx_path, sheet)

            for sheet_name, df in sheets_dict.items():
                # Build output CSV filename
                if sheet == "all" and len(sheet_names) > 1:
                    # e.g. stores_Sheet1.csv, stores_Sheet2.csv
                    csv_filename = f"{base_name}_{sheet_name}.csv"
                else:
                    # e.g. stores.csv
                    csv_filename = f"{base_name}.csv"

                csv_path = os.path.join(output_folder, csv_filename)
                df.to_csv(csv_path, index=False)

                rows, cols = df.shape
                size_kb = os.path.getsize(csv_path) / 1024
                print(f"      ✅  → {csv_filename}  ({rows} rows × {cols} cols, {size_kb:.1f} KB)")

            success.append(filename)

        except Exception as e:
            print(f"      ❌  FAILED: {e}")
            failed.append((filename, str(e)))

    # ── Summary ──────────────────────────────────────────────
    section("SUMMARY")
    print(f"  ✅  Converted : {len(success)} file(s)")
    if failed:
        print(f"  ❌  Failed    : {len(failed)} file(s)")
        for fname, err in failed:
            print(f"       • {fname} — {err}")
    else:
        print(f"  ❌  Failed    : 0")

    print(f"\n  CSVs saved to: {os.path.abspath(output_folder)}")
    print(f"\n  Next step: run  python data_profiler.py  to inspect your CSVs")
    print(f"{SEP}\n")


# ── ENTRY POINT ───────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Batch convert .xlsx files to individual .csv files"
    )
    parser.add_argument(
        "--input",  default=DEFAULT_INPUT_FOLDER,
        help=f"Folder with .xlsx files (default: {DEFAULT_INPUT_FOLDER})"
    )
    parser.add_argument(
        "--output", default=DEFAULT_OUTPUT_FOLDER,
        help=f"Folder to save .csv files (default: {DEFAULT_OUTPUT_FOLDER})"
    )
    parser.add_argument(
        "--sheet",  default="0",
        help="Sheet name, index (0-based), or 'all' to export every sheet (default: 0 = first sheet)"
    )
    args = parser.parse_args()
    convert_all(args.input, args.output, args.sheet)