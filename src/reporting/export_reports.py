import pandas as pd
import os
import os
import sys

# --- Dynamic Path Resolution ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")
LOGS_DIR = os.path.join(BASE_DIR, "logs")

for d in [DATA_DIR, REPORTS_DIR, LOGS_DIR]:
    os.makedirs(d, exist_ok=True)

# --- Configuration ---
REPORTS = {
    "Accuracy_Summary": os.path.join(DATA_DIR, "source_accuracy_comparison.csv",
    "Gemini_Health": os.path.join(DATA_DIR, "merolagani_gemini_health.csv",
    "Manual_Health": os.path.join(DATA_DIR, "merolagani_manual_health.csv",
    "Gemini_Missing_SN": os.path.join(DATA_DIR, "gemini_missing_trades.csv",
    "Manual_Missing_SN": os.path.join(DATA_DIR, "manual_missing_trades.csv",
    "Index_History": os.path.join(DATA_DIR, "nepse_index_history.csv"
}
OUTPUT_EXCEL = os.path.join(DATA_DIR, "NEPSE_Data_Health_Report.xlsx"

def combine_to_excel():
    print(f"Creating Excel report: {OUTPUT_EXCEL}")
    
    with pd.ExcelWriter(OUTPUT_EXCEL, engine='openpyxl') as writer:
        for sheet_name, csv_path in REPORTS.items():
            if os.path.exists(csv_path):
                print(f"  Adding sheet: {sheet_name}...")
                # Read CSV and write to Excel sheet
                df = pd.read_csv(csv_path)
                df.to_excel(writer, sheet_name=sheet_name, index=False)
            else:
                print(f"  Warning: {csv_path} not found. Skipping.")

    print("\nSuccessfully combined all reports into one Excel file.")

if __name__ == "__main__":
    combine_to_excel()


