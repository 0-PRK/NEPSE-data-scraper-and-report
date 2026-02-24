# 🚀 NEPSE Data Engine: The Gold Standard Dataset

A high-performance engine for the acquisition, recovery, and validation of Nepal Stock Exchange (NEPSE) trade data. This project manages over **81 Million transactions** dating back to **2014-05-05**, ensuring institutional-grade accuracy for quant research and technical analysis.

## 📊 Data Health at a Glance

| Metric | Status |
| :--- | :--- |
| **Data Coverage** | May 2014 - Present |
| **Global Accuracy** | **95.78%** (Verified vs NPR 7.5T Official Turnover) |
| **Total Transactions** | ~81,000,000+ Records |
| **Data Recovery** | Automatic Multi-Source Patching (MeroLagani, ShareSansar, Official API) |
| **OHLC Reliability** | 100% Consistency for every listed script |

👉 **[View Detailed Data Integrity & Accuracy Report](reports/GITHUB_DATA_REPORT.md)**

---

## 🛠️ Core Capabilities

### 1. Intelligent Data Recovery (The Patching Engine)
Raw data from single sources often contains gaps or sequence jumps. This engine:
- Detects **Missing S.N. (Sequence Numbers)** in the floorsheet.
- Cross-references three independent sources to "heal" data gaps.
- Validates the final "Gold CSV" against official NEPSE daily turnover benchmarks.

### 2. High-Performance Validation
Scanning 81M records is resource-intensive. Our engine:
- Utilizes **Multi-threaded Workers (30+ concurrent processes)**.
- Generates granular health reports highlighting anomalies at the script level.

### 3. Comprehensive OHLC & Floorsheet
- **Floorsheet**: Transaction-level detail including Buyer/Seller broker IDs, rate, and amount.
- **Daily Prices**: Full Open-High-Low-Close (OHLC) history since 2014.

---

## 📂 Project Architecture

- **`src/scrapers/`**: High-speed collectors for Mero Lagani, ShareSansar, and NEPSE Official API.
- **`src/validation/`**: The "Heart" of the engine—SN gap detection and data cleaning.
- **`src/reporting/`**: Automated generation of accuracy metrics and Excel health dashboards.
- **`data/`**: Organized local storage (Source data vs. Gold Standard Patched data).
- **`reports/`**: Audit logs and high-level summaries for data scientists.

---

## 🚀 Getting Started

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Verify Data Health**:
   ```bash
   # Scan millions of rows in minutes
   python src/reporting/scan_data_health.py --workers 30
   ```

3. **Generate Showcase Report**:
   ```bash
   python src/reporting/generate_github_report.py
   ```

---

## 📬 Contact & Collaboration

Looking for the most accurate NEPSE dataset for backtesting, machine learning, or financial analysis? Let's build the future of Nepali FinTech together.

- **Developer**: Pranaw Raj Kafle
- **Project**: NEPSE Edge Suite
- **Email**: pranawrajkafle.prk@gmail.com
- **LinkedIn**: https://www.linkedin.com/in/pranaw-raj-kafle/
- **WebSite**: https://www.pranawrajkafle.com.np/


---
*Disclaimer: This tool is for educational and research purposes. Data is sourced from publicly available information.*
