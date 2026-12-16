from pathlib import Path
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
import fastparquet  # noqa: F401
import pandas as pd
import requests
import sdmx

START = "2025-01"
END = "2026-12"
SERIES_KEY = "USA.USD_XDR.EOP_RT.M"
IMF_SDR_DAILY_URL = "https://www.imf.org/external/np/fin/data/rms_five.aspx"
DECIMAL_PLACES = 6

# Ensure the output data directory exists relative to the project root
OUT_DIR = Path(__file__).resolve().parent.parent / "data"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def fetch_imf_er(key: str, start: str) -> bytes:
    # Request monthly exchange rate series from IMF SDMX API and capture raw XML
    client = sdmx.Client("IMF_DATA")
    responses = []
    client.session.hooks["response"].append(lambda r, *a, **kw: responses.append(r))
    client.data("ER", key=key, params={"startPeriod": start})
    resp = responses[-1]
    resp.raise_for_status()
    return resp.content


def parse_series(xml_bytes: bytes) -> pd.DataFrame:
    # Extract observation periods and exchange rate values from SDMX XML nodes
    rows = []
    for elem in ET.fromstring(xml_bytes).iter():
        if elem.tag.split("}")[-1] != "Series":
            continue
        for obs in elem:
            val = obs.get("OBS_VALUE")
            period = obs.get("TIME_PERIOD")
            if val is not None and period is not None:
                rows.append({
                    "time_period": period,
                    "usd_per_sdr": float(val),
                })
    return pd.DataFrame(rows)


def _extract_usd_per_sdr_from_table(table) -> list[tuple[pd.Timestamp, float]]:
    # Parse date headers and "U.S. dollar" values within a single HTML table
    date_headers: list[pd.Timestamp | None] = []
    pairs: list[tuple[pd.Timestamp, float]] = []

    for tr in table.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"], recursive=False)]
        if len(cells) < 2:
            continue

        parsed_dates = [pd.to_datetime(col, errors="coerce") for col in cells[1:]]
        if sum(pd.notna(d) for d in parsed_dates) >= 2:
            date_headers = parsed_dates
            continue

        if cells[0].strip().lower() == "u.s. dollar" and date_headers:
            for dt, raw_val in zip(date_headers, cells[1:]):
                if pd.notna(dt) and raw_val:
                    cleaned = raw_val.replace(",", "").strip()
                    if cleaned:
                        pairs.append((dt.normalize(), float(cleaned)))

    return pairs


def fetch_current_month_h1(cutoff: pd.Timestamp) -> dict | None:
    # Fetch the latest daily USD per SDR rate up to H-1 from the "Currency units per SDR" table
    resp = requests.get(IMF_SDR_DAILY_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    candidates: list[tuple[pd.Timestamp, float]] = []

    # Target leaf tables that explicitly belong to the "Currency units per SDR" section
    for table in soup.find_all("table"):
        if table.find("table") is not None:
            continue
        table_text = table.get_text(" ", strip=True).lower()
        if "currency units per sdr" in table_text and "u.s. dollar" in table_text:
            for dt, val in _extract_usd_per_sdr_from_table(table):
                if dt <= cutoff:
                    candidates.append((dt, val))

    if not candidates:
        return None

    # Select the most recent observation on or before the cutoff date (H-1)
    candidates.sort(key=lambda x: x[0])
    latest_date, latest_val = candidates[-1]
    return {
        "bulan": cutoff.strftime("%Y-%m"),
        "nama_bulan": cutoff.strftime("%B %Y"),
        "tanggal_akhir_bulan": latest_date,
        "usd_per_sdr": round(latest_val, DECIMAL_PLACES),
    }


def main():
    # Fetch and validate the raw monthly exchange rate dataset
    raw_xml = fetch_imf_er(SERIES_KEY, START)
    df = parse_series(raw_xml)
    if df.empty:
        raise RuntimeError(f"Data kosong untuk key {SERIES_KEY}")

    # Convert SDMX monthly periods into standard month strings and month-end dates
    periods = pd.PeriodIndex(df["time_period"].str.replace("-M", "-", regex=False), freq="M")
    df["bulan"] = periods.strftime("%Y-%m")
    df["nama_bulan"] = periods.to_timestamp().strftime("%B %Y")
    df["tanggal_akhir_bulan"] = periods.to_timestamp(how="end").normalize()

    # Filter records up to yesterday (H-1) or the configured end period
    yesterday = pd.Timestamp.today().normalize() - pd.Timedelta(days=1)
    cutoff = min(yesterday, pd.Period(END, freq="M").end_time)
    result = (
        df[df["tanggal_akhir_bulan"] <= cutoff]
        .sort_values("tanggal_akhir_bulan")
        [["bulan", "nama_bulan", "tanggal_akhir_bulan", "usd_per_sdr"]]
        .reset_index(drop=True)
    )

    # Append active month H-1 observation when monthly data has not been released yet
    current_ym = cutoff.strftime("%Y-%m")
    if current_ym not in set(result["bulan"]):
        h1_row = fetch_current_month_h1(cutoff)
        if h1_row is not None:
            result = pd.concat([result, pd.DataFrame([h1_row])], ignore_index=True)

    # Standardize all exchange rates to exactly 6 decimal places across outputs
    result["usd_per_sdr"] = result["usd_per_sdr"].astype(float).round(DECIMAL_PLACES)

    print(result.to_string(index=False, float_format=lambda x: f"{x:.{DECIMAL_PLACES}f}"))

    # Export the final table to CSV, Excel, and Parquet formats
    csv_path = OUT_DIR / "sdr_usd_month_end.csv"
    xlsx_path = OUT_DIR / "sdr_usd_month_end.xlsx"
    parquet_path = OUT_DIR / "sdr_usd_month_end.parquet"
    result.to_csv(csv_path, index=False, float_format=f"%.{DECIMAL_PLACES}f")
    result.to_excel(xlsx_path, index=False)
    result.to_parquet(parquet_path, index=False, engine="fastparquet")
    print(f"\nSaved:\n- {csv_path}\n- {xlsx_path}\n- {parquet_path}")


if __name__ == "__main__":
    main()