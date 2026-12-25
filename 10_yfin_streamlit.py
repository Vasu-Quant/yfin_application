from datetime import date, timedelta
import io
import re
import zipfile

import pandas as pd
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Historical Daily Stock Data", page_icon="📈", layout="wide")

st.title("📈 Historical Daily Data Viewer")
st.write(
    "Enter a scrip symbol or upload a CSV file (with a **`Symbol`** column) and choose a date range "
    "to fetch daily timeframe data using `yfinance`."
)


def format_symbol(raw_symbol: str, indian_stocks: bool) -> str:
    ticker = raw_symbol.strip().upper()
    if indian_stocks and not ticker.startswith("^") and not ticker.endswith((".NS", ".BO")):
        ticker = f"{ticker}.NS"
    return ticker


def csv_filename_for(raw_symbol: str, used_names: set[str]) -> str:
    base = raw_symbol.strip().upper()
    for suffix in (".NS", ".BO"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
            break
    base = base.lstrip("^")
    safe_base = re.sub(r"[^a-zA-Z0-9_-]+", "_", base).strip("_").lower() or "symbol"
    filename = f"{safe_base}.csv"
    counter = 2
    while filename in used_names:
        filename = f"{safe_base}_{counter}.csv"
        counter += 1
    used_names.add(filename)
    return filename


def format_for_export(df: pd.DataFrame) -> pd.DataFrame:
    display_df = df.copy()
    float_cols = display_df.select_dtypes(include="floating").columns
    display_df[float_cols] = display_df[float_cols].round(2)
    display_df.index = display_df.index.strftime("%Y-%m-%d")
    return display_df


@st.cache_data(ttl=300, show_spinner=False)
def fetch_daily_data(symbol: str, start: date, end: date) -> pd.DataFrame:
    # yfinance treats `end` as exclusive, so add 1 day to include the selected End Date
    end_inclusive = end + timedelta(days=1)
    df = yf.download(
        symbol,
        start=start.isoformat(),
        end=end_inclusive.isoformat(),
        interval="1d",
        auto_adjust=False,
        progress=False,
    )

    if df.empty:
        return df

    # Flatten MultiIndex columns returned by recent yfinance versions for a single ticker
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df.columns.name = None

    # Arrange columns in standard OHLCV order
    preferred = [c for c in ["Open", "High", "Low", "Close", "Adj Close", "Volume"] if c in df.columns]
    extra = [c for c in df.columns if c not in preferred]
    df = df[preferred + extra]

    df.index.name = "Date"
    df = df.sort_index()
    return df


with st.form("query_form"):
    col1, col2, col3 = st.columns([2, 1, 1])

    with col1:
        symbol_input = st.text_input(
            "Scrip Symbol",
            value="^NSEI",
            placeholder="e.g. ^NSEI, RELIANCE, TCS, AAPL",
            help="Use Yahoo Finance ticker format, or check 'Indian Stocks' below to append .NS automatically.",
        )
        indian_stocks = st.checkbox(
            "Indian Stocks",
            value=False,
            help="Automatically adds '.NS' after each symbol name (for NSE stocks).",
        )

    with col2:
        from_date = st.date_input(
            "From Date",
            value=date.today() - timedelta(days=365),
            max_value=date.today(),
        )

    with col3:
        end_date = st.date_input(
            "End Date",
            value=date.today(),
            max_value=date.today(),
        )

    uploaded_csv = st.file_uploader(
        "Or Upload CSV File (must contain a 'Symbol' column)",
        type=["csv"],
        help="When a CSV file is uploaded, historical daily data is fetched for every symbol in the 'Symbol' column and packaged into a ZIP file.",
    )

    submitted = st.form_submit_button("Get Historical Data", type="primary")

if submitted:
    if from_date > end_date:
        st.session_state.pop("last_result", None)
        st.error("'From Date' must be on or before 'End Date'.")
    elif uploaded_csv is not None:
        try:
            symbols_df = pd.read_csv(uploaded_csv)
            symbols_df.columns = [str(col).strip() for col in symbols_df.columns]
        except Exception as exc:
            st.session_state.pop("last_result", None)
            st.error(f"Could not read the uploaded CSV file: {exc}")
            symbols_df = None

        if symbols_df is not None:
            if "Symbol" not in symbols_df.columns:
                st.session_state.pop("last_result", None)
                found_cols = ", ".join(symbols_df.columns) if len(symbols_df.columns) else "none"
                st.error(
                    f"The uploaded CSV must contain a column named **Symbol**. "
                    f"Columns found: {found_cols}"
                )
            else:
                raw_symbols = [
                    str(val).strip()
                    for val in symbols_df["Symbol"].dropna().tolist()
                    if str(val).strip()
                ]
                # Deduplicate after applying ticker formatting while keeping order
                pairs: list[tuple[str, str]] = []
                seen_tickers: set[str] = set()
                for raw in raw_symbols:
                    ticker = format_symbol(raw, indian_stocks)
                    if ticker not in seen_tickers:
                        seen_tickers.add(ticker)
                        pairs.append((raw, ticker))

                if not pairs:
                    st.session_state.pop("last_result", None)
                    st.warning("No symbols were found under the 'Symbol' column.")
                else:
                    zip_buffer = io.BytesIO()
                    used_names: set[str] = set()
                    succeeded: list[dict[str, object]] = []
                    failed: list[dict[str, str]] = []

                    progress_bar = st.progress(0, text="Starting downloads...")
                    total = len(pairs)

                    with zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
                        for idx, (raw, ticker) in enumerate(pairs, start=1):
                            progress_bar.progress(
                                (idx - 1) / total,
                                text=f"Fetching {ticker} ({idx}/{total})...",
                            )
                            try:
                                df = fetch_daily_data(ticker, from_date, end_date)
                            except Exception as exc:
                                failed.append({"Symbol": raw, "Ticker": ticker, "Reason": str(exc)})
                                continue

                            if df.empty:
                                failed.append({"Symbol": raw, "Ticker": ticker, "Reason": "No data returned"})
                                continue

                            export_df = format_for_export(df)
                            fname = csv_filename_for(raw, used_names)
                            zf.writestr(fname, export_df.to_csv(float_format="%.2f").encode("utf-8"))
                            succeeded.append(
                                {
                                    "Symbol": raw,
                                    "Ticker": ticker,
                                    "File": fname,
                                    "Trading Days": len(export_df),
                                }
                            )

                    progress_bar.empty()

                    st.session_state["last_result"] = {
                        "mode": "batch",
                        "from_date": from_date,
                        "end_date": end_date,
                        "indian_stocks": indian_stocks,
                        "succeeded": succeeded,
                        "failed": failed,
                        "zip_bytes": zip_buffer.getvalue(),
                        "zip_name": f"historical_data_{from_date}_{end_date}.zip",
                    }
    else:
        raw_symbol = symbol_input.strip()
        if not raw_symbol:
            st.session_state.pop("last_result", None)
            st.warning("Please enter a valid scrip symbol or upload a CSV file.")
        else:
            ticker = format_symbol(raw_symbol, indian_stocks)
            with st.spinner(f"Fetching daily data for {ticker}..."):
                try:
                    data = fetch_daily_data(ticker, from_date, end_date)
                except Exception as exc:
                    st.session_state.pop("last_result", None)
                    st.error(f"Failed to fetch data for '{ticker}': {exc}")
                    data = None

            if data is not None:
                if data.empty:
                    st.session_state.pop("last_result", None)
                    st.warning(
                        f"No data found for **{ticker}** between **{from_date}** and **{end_date}**. "
                        "Check the symbol format (e.g. `RELIANCE.NS`, `^NSEI`, `AAPL`) or try a wider date range."
                    )
                else:
                    st.session_state["last_result"] = {
                        "mode": "single",
                        "symbol": ticker,
                        "from_date": from_date,
                        "end_date": end_date,
                        "data": data,
                    }

result = st.session_state.get("last_result")

if result is not None:
    if result["mode"] == "batch":
        succeeded = result["succeeded"]
        failed = result["failed"]
        st.subheader(f"Batch Download Summary ({result['from_date']} to {result['end_date']})")

        b1, b2, b3 = st.columns(3)
        b1.metric("Total Symbols", len(succeeded) + len(failed))
        b2.metric("Downloaded", len(succeeded))
        b3.metric("Failed / Empty", len(failed))

        if succeeded:
            st.download_button(
                label=f"Download ZIP ({len(succeeded)} CSV file{'s' if len(succeeded) != 1 else ''})",
                data=result["zip_bytes"],
                file_name=result["zip_name"],
                mime="application/zip",
                type="primary",
            )
            st.dataframe(pd.DataFrame(succeeded), width="stretch", hide_index=True)
        else:
            st.warning("No historical data could be downloaded for any symbol in the CSV file.")

        if failed:
            with st.expander(f"Symbols with no data or errors ({len(failed)})"):
                st.dataframe(pd.DataFrame(failed), width="stretch", hide_index=True)

    elif result["mode"] == "single":
        symbol = result["symbol"]
        data = result["data"]
        st.subheader(f"{symbol} — Daily Data ({result['from_date']} to {result['end_date']})")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Trading Days", len(data))
        if "Close" in data.columns and not data["Close"].dropna().empty:
            m2.metric("Latest Close", f"{float(data['Close'].dropna().iloc[-1]):,.2f}")
        if "High" in data.columns and not data["High"].dropna().empty:
            m3.metric("Period High", f"{float(data['High'].dropna().max()):,.2f}")
        if "Low" in data.columns and not data["Low"].dropna().empty:
            m4.metric("Period Low", f"{float(data['Low'].dropna().min()):,.2f}")

        if "Close" in data.columns:
            st.line_chart(data["Close"], width="stretch")

        display_df = format_for_export(data)
        float_cols = display_df.select_dtypes(include="floating").columns
        col_config = {col: st.column_config.NumberColumn(format="%.2f") for col in float_cols}
        st.dataframe(display_df, width="stretch", column_config=col_config)

        csv_bytes = display_df.to_csv(float_format="%.2f").encode("utf-8")
        st.download_button(
            label="Download CSV",
            data=csv_bytes,
            file_name=f"{symbol.replace('^', '')}_{result['from_date']}_{result['end_date']}_daily.csv",
            mime="text/csv",
        )
