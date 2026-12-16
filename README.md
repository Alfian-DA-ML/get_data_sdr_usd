# IMF SDR to USD Exchange Rate Extractor

Skrip Python untuk menarik data nilai tukar akhir periode (_End-of-Period Rate_) **SDR ke USD (`USA.USD_XDR.EOP_RT.M`)** dari IMF SDMX API dan menyimpannya ke format CSV, Excel, dan Parquet.

## Cara Kerja Skrip

1. **Fetch Data (`fetch_imf_er`)**: Mengambil data XML SDMX dari endpoint dataflow `ER` milik IMF mulai dari periode awal (`START = "2025-01"`).
2. **Parse XML (`parse_series`)**: Membaca node `Series` dan `Obs` pada XML untuk mengekstrak periode waktu (`TIME_PERIOD`) serta nilai kurs (`OBS_VALUE`).
3. **Format & Filter (`main`)**: Mengonversi periode bulanan menjadi format `YYYY-MM`, nama bulan, dan tanggal akhir bulan, lalu menyaring data hingga batas H-1 atau periode akhir (`END = "2026-12"`).
4. **Export**: Menyimpan tabel hasil ke dalam folder `data/` dengan nama `sdr_usd_month_end.csv`, `sdr_usd_month_end.xlsx`, dan `sdr_usd_month_end.parquet`.

Kekurangan: START dan END DATE masih hardcode

## Struktur Folder

```text
.
├── data/
│   ├── sdr_usd_month_end.csv
│   └── sdr_usd_month_end.xlsx
│   └── sdr_usd_month_end.parquet
├── script/
│   └── get_data.py
├── main.py
├── pyproject.toml
├── uv.lock
└── README.md
```
