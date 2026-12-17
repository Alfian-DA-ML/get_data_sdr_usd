# IMF SDR to USD Exchange Rate Extractor

Skrip Python untuk menarik data nilai tukar akhir periode (_End-of-Period Rate_) **SDR ke USD (`1 SDR = X USD`, kisaran `1.30–1.38`)** dengan presisi seragam **6 angka di belakang koma**, menggabungkan data bulanan IMF SDMX (`USA.USD_XDR.EOP_RT.M`) dengan data harian bulan berjalan dari halaman IMF `rms_five.aspx`, lalu menyimpannya ke format CSV, Excel, dan Parquet.

---

## Analogi: Seperti Buku Kas Bulanan & Catatan Harian

Proses penyusunan rekap kurs akhir bulan untuk kebutuhan pelaporan dapat diibaratkan seperti ini:

- **Data Bulanan IMF SDMX (`USA.USD_XDR.EOP_RT.M`)** ibarat **rekap resmi akhir bulan yang baru dicetak setelah bulannya selesai**. Untuk bulan-bulan yang sudah lewat, angkanya sudah resmi per akhir bulan (`31`, `30`, atau `28`). Tapi untuk **bulan yang sedang berjalan**, angka resminya belum keluar karena bulannya belum beres.
- **Halaman IMF `rms_five.aspx` (`Currency units per SDR` -> `U.S. dollar`)** ibarat **catatan harian 5 hari terakhir**. Kalau bulan berjalan belum punya angka bulanan di SDMX, skrip melongok catatan 5 harian ini dan mengambil tanggal terbaru yang tidak melewati batas tanggal acuan (`H-1` waktu `America/New_York`).
- **Kolom `tanggal_akhir_bulan`** menunjukkan tanggal observasi dari baris tersebut: untuk bulan yang sudah terbit di SDMX isinya tanggal akhir bulan kalender; untuk bulan berjalan yang masih pakai data harian, isinya tanggal kurs harian yang berhasil diambil.

---

## Cara Kerja Skrip

1. **Fetch Data (`fetch_imf_er`)**: Mengambil data XML SDMX dari IMF mulai dari periode awal yang dinamis (`<ref_year - 1>-01` secara _default_, atau sesuai `--start` / `SDR_START`).
2. **Parse XML (`parse_series`)**: Membaca node `Series` dan `Obs` pada XML untuk mengambil periode (`TIME_PERIOD`) serta nilai kurs (`OBS_VALUE`).
3. **Format, Fallback Bulan Berjalan & Filter (`resolve_window`, `fetch_current_month_rate`, `main`)**: Menghitung batas tanggal acuan (`H-1` waktu `America/New_York` secara _default_, atau sesuai `--as-of`), mengambil data harian bulan berjalan dari `rms_five.aspx` jika data bulanan SDMX untuk bulan tersebut belum tersedia, lalu menyaring rentang periode dan menyeragamkan nilai ke **6 angka di belakang koma**.
4. **Export**: Menyimpan tabel hasil ke folder `data/` dengan nama `sdr_usd_month_end.csv`, `sdr_usd_month_end.xlsx`, dan `sdr_usd_month_end.parquet`.

---

## Contoh Nyata Pengambilan Data (Skenario & Studi Kasus)

### 1. Jalan Normal Saat Tengah Bulan: Kamis, 17 Desember 2026

Misalnya skrip dijalankan pada **17 Desember 2026** tanpa argumen tambahan:

- **Batas acuan (`H-1`):** Mundur 1 hari menjadi **16 Desember 2026** (mengikuti zona waktu `America/New_York`).
- **Rentang awal otomatis:** Karena sekarang tahun `2026`, awal tahun otomatis mundur 1 tahun menjadi **`2025-01`** (`January 2025`).
- **Data yang masuk:**
  - `2025-01` s.d. `2026-11`: Diambil dari data bulanan IMF SDMX (`2025-01-31` sampai `2026-11-30`).
  - `2026-12`: Belum ada di data bulanan SDMX karena bulan Desember belum selesai. Skrip otomatis mengambil dari tabel 5 harian `rms_five.aspx` (`Currency units per SDR` -> `U.S. dollar`), memilih tanggal terbaru yang tidak lewat dari batas acuan (misalnya **`2026-12-15`**, nilai **`1.330040`**).

### 2. Menarik Data Sampai Tanggal Tertentu: Misal `--as-of 2026-12-11`

Untuk mengecek posisi kurs seolah-olah skrip dijalankan dengan tanggal acuan **11 Desember 2026**:

- Skrip tidak memakai `H-1` hari ini, melainkan membatasi sampai **`2026-12-11`**.
- Untuk baris `2026-12`, skrip mengambil kurs harian terakhir yang tanggalnya paling dekat dan tidak lewat dari `2026-12-11` (yaitu **`2026-12-11`**, nilai **`1.335450`**)—bukan kurs tanggal `2026-12-15`.

### 3. Menarik Mulai Tahun Tertentu Saja: Misal `--start 2026-01`

Jika hanya dibutuhkan data mulai awal **Januari 2026** sampai sekarang (tanpa membawa data tahun 2025):

- Baris pertama langsung mulai dari **`2026-01`** (`2026-01-31`), lalu berlanjut tiap bulan sampai bulan berjalan (`2026-12`).

### 4. Saat Pergantian Tahun ke 2027 (Tanpa Edit Kode)

Saat skrip ini dipakai kembali pada tahun **2027** tanpa mengubah satu baris kode pun:

- Awal tahun otomatis ikut bergeser menjadi **`2026-01`** (`2027 - 1 = 2026`), dan batas akhir otomatis mengikuti bulan aktif di `2027`.
- Kalau di awal bulan baru data bulanan SDMX bulan lalu belum terbit dan tanggalnya sudah di luar jendela 5 hari `rms_five.aspx`, skrip tetap berjalan aman tanpa _crash_ dan melewati baris bulan yang belum tersedia tersebut.

---

## Struktur Folder

```text
.
├── data/
│   ├── sdr_usd_month_end.csv
│   ├── sdr_usd_month_end.xlsx
│   └── sdr_usd_month_end.parquet
├── script/
│   └── get_data.py
├── main.py
├── pyproject.toml
├── uv.lock
└── README.md
```
