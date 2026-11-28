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
