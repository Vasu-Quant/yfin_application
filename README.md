# Historical Daily Stock Data Viewer

A Streamlit web application that fetches historical daily timeframe (`1d`) OHLCV stock data using `yfinance`. It supports both single-symbol lookup and batch CSV uploads exported as a ZIP archive of individual CSV files.

## Features

- **Single-Symbol Lookup:** Enter any Yahoo Finance ticker (e.g., `^NSEI`, `RELIANCE`, `TCS`, `AAPL`), pick a **From Date** and **End Date**, and view summary metrics, a closing price chart, and the historical daily table.
- **Indian Stocks Toggle:** Check the **Indian Stocks** box below the scrip symbol input to automatically append `.NS` to tickers (skips symbols that already end in `.NS`/`.BO` or start with `^`).
- **Batch CSV Download (ZIP):** Upload a CSV file containing a `Symbol` column to download daily historical data for all symbols at once. Each successful symbol is saved as a separate lowercase CSV inside a ZIP file (e.g., `reliance.csv`, `tcs.csv`).
- **2-Decimal Formatting:** All floating-point price columns (`Open`, `High`, `Low`, `Close`, `Adj Close`) are rounded and formatted to 2 decimal places in both the on-screen table and exported CSVs, while integer `Volume` values stay whole.
- **Inclusive Date Range:** Automatically handles Yahoo Finance's exclusive end date so data includes the selected **End Date**.
- **Built-in Caching & Error Handling:** Uses `@st.cache_data` (5-minute TTL), validates date ranges and CSV columns, deduplicates tickers, and reports failed or empty symbols without stopping a batch run.

## Project Files

- `10_yfin_streamlit.py` — Main Streamlit application
- `requirements.txt` — Python dependencies

## Setup

Create and activate a virtual environment (optional if `venv` already exists):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Usage

Run the Streamlit app:

```powershell
.\venv\Scripts\python.exe -m streamlit run 10_yfin_streamlit.py
```

### Single Symbol
1. Enter a scrip symbol (e.g., `^NSEI`, `AAPL`, or `RELIANCE` with **Indian Stocks** checked).
2. Select **From Date** and **End Date**.
3. Click **Get Historical Data** to view metrics, the closing price chart, the data table, and download the CSV.

### Batch CSV Upload
Prepare a CSV file with a `Symbol` column:

```csv
Symbol
RELIANCE
TCS
INFY
```

1. Check **Indian Stocks** if the tickers need `.NS` appended.
2. Select **From Date** and **End Date**.
3. Upload the CSV file and click **Get Historical Data**.
4. Review the download summary and click **Download ZIP** to get `reliance.csv`, `tcs.csv`, `infy.csv`, etc.

## Notes

- Yahoo Finance treats NSE tickers with `.NS`, BSE tickers with `.BO`, and indices with a leading `^` (e.g., `^NSEI`).
- Output CSVs use `YYYY-MM-DD` date strings and standard column order: `Date,Open,High,Low,Close,Adj Close,Volume`.
