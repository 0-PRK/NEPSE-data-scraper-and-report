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
import csv

# --- Configuration ---
INDEX_FILE = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\nepse_index_history.csv"
GEMINI_HEALTH = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\merolagani_gemini_health.csv"
MANUAL_HEALTH = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\merolagani_manual_health.csv"
OUTPUT_FILE = r"C:\My Files\NEPSE Trading\nepse-edge-dashboard\data\source_accuracy_comparison.csv"

def load_health_data(filepath):
    """Loads turnover and actual row counts from health CSV."""
    data = {}
    if not os.path.exists(filepath):
        return data
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            d = row.get("Date")
            to = row.get("Total_Turnover")
            rows = row.get("Actual_Rows")
            if d:
                data[d] = {
                    "turnover": float(to.replace(',', '')) if to else 0.0,
                    "rows": int(rows.replace(',', '')) if rows else 0
                }
    return data

def load_official_turnover(filepath):
    """Loads official turnover from index history CSV."""
    data = {}
    if not os.path.exists(filepath):
        return data
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            d = row.get("Date")
            v = row.get("Turnover")
            if d:
                try:
                    data[d] = float(v.replace(',', ''))
                except:
                    data[d] = 0.0
    return data

def calculate_accuracy(val, official):
    if not official or official == 0:
        return 0.0
    return max(0.0, (1 - abs(val - official) / official) * 100)

def main():
    official_data = load_official_turnover(INDEX_FILE)
    gemini_data = load_health_data(GEMINI_HEALTH)
    manual_data = load_health_data(MANUAL_HEALTH)

    # Sort all dates from the ground truth
    all_dates = sorted(list(official_data.keys()), reverse=True)
    
    results = []
    headers = ["Date", "Official_TO", "Gemini_Sum", "Gemini_Accuracy%", "Manual_Sum", "Manual_Accuracy%", "Most_Accurate"]

    for d in all_dates:
        off = official_data[d]
        
        g_info = gemini_data.get(d, {"turnover": 0.0, "rows": 0})
        m_info = manual_data.get(d, {"turnover": 0.0, "rows": 0})
        
        g_val = g_info["turnover"]
        m_val = m_info["turnover"]
        
        g_rows = g_info["rows"]
        m_rows = m_info["rows"]

        if off > 0:
            # Case 1: Official Turnover exists, compare accuracy
            g_acc = calculate_accuracy(g_val, off)
            m_acc = calculate_accuracy(m_val, off)
            
            if abs(g_acc - m_acc) < 1e-7:
                winner = "BOTH_MATCH"
            elif g_acc > m_acc:
                winner = "GEMINI"
            else:
                winner = "MANUAL"
        else:
            # Case 2: Official turnover is 0 or missing, compare row counts
            g_acc = 0.0
            m_acc = 0.0
            if g_rows > m_rows:
                winner = "GEMINI (More trades)"
            elif m_rows > g_rows:
                winner = "MANUAL (More trades)"
            elif g_rows == m_rows and g_rows > 0:
                winner = "BOTH_MATCH"
            else:
                winner = "NONE"
            
        results.append([
            d, 
            off, 
            g_val, 
            f"{g_acc:.4f}%" if off > 0 else "N/A", 
            m_val, 
            f"{m_acc:.4f}%" if off > 0 else "N/A", 
            winner
        ])

    with open(OUTPUT_FILE, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(results)

    print(f"Accuracy report saved to {OUTPUT_FILE}")
    
    # Print sample showing the "More trades" logic (likely in older dates)
    print("\nSample of Accuracy Comparison (Older dates often missing Official TO):")
    print(f"{'Date':<12} | {'Official':<12} | {'Gemini Acc%':<12} | {'Manual Acc%':<12} | {'Winner'}")
    print("-" * 90)
    # Mix of recent and older to show both logics
    for r in results[:10] + results[-10:]:
        print(f"{r[0]:<12} | {r[1]:>12.0f} | {r[3]:<12} | {r[5]:<12} | {r[6]}")

if __name__ == "__main__":
    main()


