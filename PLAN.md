# DevSquad — Hack Days in Pekanbaru (28 Nov 2026)

- **Event:** MLH Hack Days in Pekanbaru (Deadline: **16:00 WIB**)
- **Challenge Target:** **Best Use of the Google Gemini API**
- **Hardware:** Arduino UNO Q (_standalone_, tanpa sensor/aktuator tambahan)
- **Tim (2 Orang):**
  1. Muhammad Rayhan Syah
  2. Indah Purnama sari

## Hardware Onboard Arduino UNO Q

- **Linux MPU:** Qualcomm QRB2210 (Debian Linux, Wi-Fi 5, Bluetooth 5.1, Python/Docker)
- **Real-Time MCU:** STM32U585 (Zephyr OS) — terhubung ke MPU via **Bridge (RPC)**
- **Display & Indikator Bawaan:**
  - **8×13 LED Matrix** (104 LED, dikontrol MCU)
  - **Onboard RGB LEDs** (kontrol via Linux `/sys/class/leds` dan/atau MCU GPIO)

## Opsi Ide Proyek (UNO Q + Gemini API)

1. **Gemini Pixel-Matrix & Mood Board:** Web UI di UNO Q → user kirim prompt → Gemini API generate pola 8×13 pixel art + warna RGB + teks → tampil real-time di LED Matrix & RGB LED via Bridge.
2. **Wi-Fi / BLE Room Activity Radar:** Radio Wi-Fi/BLE bawaan UNO Q scan kepadatan perangkat sekitar → Gemini API analisis status ruangan → tampil indikator di LED Matrix & RGB LED.
3. **Gemini Game Master di LED Matrix:** Browser jadi controller → Gemini API jadi Game Master (tebak pola / teka-teki visual) → petunjuk tampil di 8×13 LED Matrix.

## Pembagian Peran (2 Orang)

1. **Orang 1 — MCU & Hardware Display (STM32 / C++):**
   - Implementasi kontrol **8×13 LED Matrix** (pola piksel, animasi, _scrolling text_) & **onboard RGB LED**.
   - Ekspos fungsi kontrol lewat **Bridge RPC** agar bisa dipanggil dari sisi Linux.
2. **Orang 2 — Linux MPU, Gemini API, Web UI & Submission:**
   - Buat service Python di Debian UNO Q untuk memanggil **Google Gemini API** (_structured JSON output_) dan meneruskannya ke Bridge.
   - Buat Web UI ringan untuk interaksi demo dari browser, lengkapi `README.md`, screenshot, dan siapkan submission MLH.

## Checklist Aturan MLH & Submission

- [x] Kedua anggota tim sudah **register, check-in, dan bergabung** di proyek `devsquad` di MLH.
- [ ] Repo GitHub tetap **Public** selama dan setelah penjurian.
- [ ] `.gitignore` aktif; `GEMINI_API_KEY` hanya disimpan di `.env` (jangan pernah di-commit!).
- [ ] `README.md` mencantumkan teknologi & penggunaan AI (Gemini API + AI coding tools).
- [ ] Submit final ke MLH sebelum **16:00 WIB** (lengkapi nama proyek final, deskripsi, teknologi, dan screenshot).

---

## Rancangan Proyek Terpilih: Terminal Presensi, Bahan Sidang & Evaluasi DKD Riau

Sistem presensi *offline-first*, distribusi otomatis bahan sidang dari storage **32GB eMMC** UNO Q, serta rekap notulen & tanya-jawab aturan berbasis **Google Gemini API** untuk **Sidang Paripurna Daerah (Sidparida) DKD Gerakan Pramuka Riau** (tanpa modul RFID/sensor/aktuator tambahan).

### 1. Arsitektur Dual-Brain (Arduino UNO Q)

- **Sisi MCU (`sketch/sketch.ino` — STM32):**
  - Menerima status dari Python via `Bridge.provide("show_status", ...)` untuk mengendalikan **8×13 LED Matrix** dan **onboard RGB LED**:
    - `"OK"` → Ikon centang (`✓`) / kode DKC + RGB **Hijau**.
    - `"DUP"` → Tanda `=` + RGB **Kuning**.
    - `"ERR"` → Ikon `X` + RGB **Merah**.
    - *Standby* → Teks berjalan `"DKD RIAU"` / counter hadir + RGB **Biru**.
  - Memanfaatkan **onboard push button** untuk mengganti mode tampilan LED Matrix (Counter Kehadiran ↔ Status Kuorum).
- **Sisi Linux MPU (`python/main.py` — Debian):**
  - **SQLite (`dkd_riau.db`):** Menyimpan tabel `delegates` (12 DKC Kab/Kota se-Riau), `activities`, `attendance`, dan `meeting_notes`.
  - **Storage 32GB eMMC (`python/materials/`):** Menyimpan paket bahan Sidparida (PDF/ZIP) yang **otomatis ter-download** ke HP peserta saat *check-in* via Web UI/QR berhasil (disertai tombol unduh manual cadangan).
  - **Web UI Lokal (FastAPI/Flask):** Dashboard rekap kehadiran 12 DKC, status kuorum, form *check-in* QR/manual (memicu `Bridge.call("show_status", ...)`), input catatan rapat, dan antarmuka AI.
  - **Google Gemini API (`google-genai`, model `gemini-2.5-flash`):**
    - `POST /api/generate-minutes`: Mengolah rekap kehadiran SQLite + catatan sidang menjadi draf notulen & evaluasi resmi DKD Riau.
    - `POST /api/ask-rules`: Tanya-jawab interaktif isi bahan sidang & aturan AD/ART / PP Dewan Kerja (`python/docs/aturan_dk.txt`).

### 2. Struktur Proyek

```text
devsquad/
├── sketch/
│   └── sketch.ino          # Kontrol LED Matrix 8x13, onboard RGB LED, push button & Bridge
├── python/
│   ├── main.py             # Bridge listener + FastAPI/Flask + SQLite + Auto-Download + Gemini API
│   ├── db.py               # Skema & query SQLite (delegates, activities, attendance, notes)
│   ├── materials/          # Bahan Sidparida di 32GB eMMC (auto-download saat check-in)
│   ├── docs/
│   │   └── aturan_dk.txt   # Ringkasan AD/ART & PP Dewan Kerja untuk konteks Gemini
│   └── templates/
│       └── index.html      # Dashboard DKC se-Riau, check-in + auto-download, catatan & chat Gemini
├── requirements.txt
├── .env                    # GEMINI_API_KEY=... (JANGAN di-commit)
└── .gitignore              # Pastikan .env dan *.db diabaikan
```

### 3. Langkah Implementasi Cepat (Target < 16:00 WIB)

1. **Setup Repo & Environment:** Pastikan `.gitignore` mengecualikan `.env` dan `*.db`; siapkan `requirements.txt` (`fastapi`, `uvicorn`, `google-genai`, `python-dotenv`).
2. **Database & Bahan Sidang (`db.py` & `materials/`):** Buat skema 4 tabel SQLite + *seed* data dummy 12 DKC Kab/Kota se-Riau dan masukkan file bahan sidang ke `python/materials/`.
3. **Kode MCU (`sketch.ino`):** Implementasikan `Arduino_RouterBridge.h`, `ArduinoGraphics.h`, `Arduino_LED_Matrix.h`, tombol bawaan, dan fungsi `show_status`.
4. **Backend & Gemini (`main.py`):** Hubungkan Bridge, endpoint `/api/checkin` (auto-trigger download + LED Matrix), `/api/summary`, `/api/notes`, `/api/generate-minutes`, dan `/api/ask-rules`.
5. **Web UI & Demo (`index.html`):** Buat dashboard responsif, uji alur *check-in* → LED Matrix menyala → bahan Sidparida otomatis ter-download → generate notulen AI, lalu ambil screenshot untuk submission MLH.
