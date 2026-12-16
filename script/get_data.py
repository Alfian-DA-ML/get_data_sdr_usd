from pathlib import Path
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
import pandas as pd
import fastparquet
import requests
import sdmx

START = "2025-01"
END = "2026-12"
SERIES_KEY = "USA.USD_XDR.EOP_RT.M"
IMF_SDR_DAILY_URL = "https://www.imf.org/external/np/fin/data/rms_five.aspx"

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


def fetch_current_month_h1(cutoff: pd.Timestamp) -> dict | None:
    # Fetch the latest daily USD per SDR rate up to H-1 from IMF's five-day table
    resp = requests.get(IMF_SDR_DAILY_URL, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    date_headers: list[pd.Timestamp | None] = []
    candidates: list[tuple[pd.Timestamp, float]] = []

    for tr in soup.select("table tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"], recursive=False)]
        if len(cells) < 2:
            continue

        # Parse date header rows in the table (e.g., ['', 'December 15, 2026', ...])
        parsed_dates = [pd.to_datetime(col, errors="coerce") for col in cells[1:]]
        if sum(pd.notna(d) for d in parsed_dates) >= 2:
            date_headers = parsed_dates
            continue

        # Read the "Currency units per SDR" U.S. dollar row (values around 1.3x USD per SDR)
        if cells[0] == "U.S. dollar" and date_headers:
            for dt, raw_val in zip(date_headers, cells[1:]):
                if pd.notna(dt) and dt <= cutoff and raw_val:
                    val = float(raw_val.replace(",", ""))
                    if val > 1.0:
                        candidates.append((dt.normalize(), val))

    if not candidates:
        return None

    # Select the most recent observation on or before the cutoff date (H-1)
    candidates.sort(key=lambda x: x[0])
    latest_date, latest_val = candidates[-1]
    return {
        "bulan": cutoff.strftime("%Y-%m"),
        "nama_bulan": cutoff.strftime("%B %Y"),
        "tanggal_akhir_bulan": latest_date,
        "usd_per_sdr": latest_val,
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

    print(result.to_string(index=False))

    # Export the final table to both CSV and Excel formats
    csv_path = OUT_DIR / "sdr_usd_month_end.csv"
    xlsx_path = OUT_DIR / "sdr_usd_month_end.xlsx"
    parquet_path = OUT_DIR / "sdr_usd_month_end.parquet"
    result.to_csv(csv_path, index=False)
    result.to_excel(xlsx_path, index=False)
    result.to_parquet(parquet_path, index=False)
    print(f"\nSaved:\n- {csv_path}\n- {xlsx_path}\n- {parquet_path}")


if __name__ == "__main__":
    main()