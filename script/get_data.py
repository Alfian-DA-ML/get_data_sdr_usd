from pathlib import Path
import xml.etree.ElementTree as ET
import pandas as pd
import sdmx

START = "2025-01"
END = "2026-12"
SERIES_KEY = "USA.USD_XDR.EOP_RT.M"

# Ensure the output data directory exists relative to the project root
OUT_DIR = Path(__file__).resolve().parent.parent / "data"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def fetch_imf_er(key: str, start: str) -> bytes:
    # Request exchange rate series from IMF SDMX API and capture the raw XML response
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


def main():
    # Fetch and validate the raw exchange rate dataset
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

    print(result.to_string(index=False))

    # Export the final table to both CSV and Excel formats
    csv_path = OUT_DIR / "sdr_usd_month_end.csv"
    xlsx_path = OUT_DIR / "sdr_usd_month_end.xlsx"
    result.to_csv(csv_path, index=False)
    result.to_excel(xlsx_path, index=False)
    print(f"\nSaved:\n- {csv_path}\n- {xlsx_path}")


if __name__ == "__main__":
    main()