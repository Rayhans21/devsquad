# KPDK Terminal — Attendance & Daily Evaluation Terminal (KPDK Daerah Riau 2027)

> **MLH Hack Days Pekanbaru** — Category: **Best Use of the Google Gemini API**

## Problem

Leadership courses and Scout camps (*Kursus Pengelola Dewan Kerja / KPDK*) in Riau frequently take place at campsites or training halls with weak or unavailable internet connectivity. Organizers still need reliable per-session attendance tracking across 12 regencies/cities, easy distribution of session materials to participants' phones, and structured daily evaluation minutes.

## Solution

**KPDK Terminal** runs on an **Arduino UNO Q** (dual-brain Linux MPU + STM32 MCU, without external sensors/modules) and also supports a local laptop **mock mode** for development:

- **Offline-First Check-in & Materials:** Participants connect to the local Wi-Fi network on their phones, check in per session via a mobile-first web UI, and immediately receive a **"Unduh bahan"** (Download material) button.
- **Physical & Virtual 8×13 LED Matrix Feedback:** Check-in states (`OK`, `DUP`, `ERR`), standby progress bar / 2-digit count, threshold blink, and AI completion sparkle are rendered as 104-byte grayscale frames via the Router Bridge (`Bridge.call("draw", ...)`), mirrored live on the web UI's virtual 8×13 LED grid.
- **Gemini AI Evaluation & Material Q&A (with Offline Fallback):** When internet is available, Google Gemini generates structured JSON daily minutes and answers questions strictly from `python/docs/materi_kpdk.txt` with section citations. When offline or unconfigured, the app falls back cleanly to deterministic templates without crashing.

## Architecture

```text
+-------------------+      Local Wi-Fi       +----------------------------------------+
| Participant Phone | <===================> | Arduino UNO Q (Linux MPU / Debian)     |
|  (Mobile Browser) |                       |  - WebUI / FastAPI + SQLite (UTC->WIB) |
+-------------------+                       |  - Local Session Materials (.md)       |
                                            |  - Google Gemini API (when online)     |
                                            +-------------------+--------------------+
                                                                | Router Bridge (104-byte frame)
                                                                v
                                            +----------------------------------------+
                                            | Arduino UNO Q (STM32 MCU / Sketch)     |
                                            |  - 8x13 LED Matrix + Onboard RGB LEDs  |
                                            +----------------------------------------+
```

## How Google Gemini API Is Used

1. **Structured Daily Minutes (`POST /api/generate-minutes`):** Sends SQLite session attendance summary and organizer notes to `google-genai` using `response_mime_type="application/json"` and a Pydantic schema (`ringkasan`, `keputusan`, `tindak_lanjut`, `evaluasi`, `pesan_singkat`).
2. **Grounded Material Q&A (`POST /api/ask`):** Passes `python/docs/materi_kpdk.txt` in-prompt and requires Gemini to cite referenced section names/numbers (`bagian_dirujuk`) and refuse to answer if the topic is absent from the document.
3. **Model Fallback & Offline Resilience:** Sequentially tries `GEMINI_MODEL`, `gemini-3.8-flash`, `gemini-3.5-flash`, and `gemini-3.5-flash-lite` (20s timeout, 1 retry). A cached `HEAD` check to `generativelanguage.googleapis.com` (2s timeout, 10s cache) routes offline requests directly to a template-based fallback (`fallback: true`).

## Running on a Laptop (Mock Mode)

```bash
# 1. Create virtual environment & install dependencies
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate
pip install -r requirements.txt

# 2. Optional: configure .env (copy from .env.example and set GEMINI_API_KEY)
# Leave GEMINI_API_KEY empty to test offline fallback mode.

# 3. Start local FastAPI server on 0.0.0.0:8000
python python/server_local.py
```

Open `http://localhost:8000` in your browser.

## Running on Arduino UNO Q (Arduino App Lab)

1. Open **Arduino App Lab** and import this project folder (`app.yaml`, `sketch/sketch.ino`, and `python/`).
2. Copy `.env.example` to `.env` on the board if you want to enable `GEMINI_API_KEY`.
3. Upload/run the project from App Lab (`python/main.py` uses `WebUI` and `App.run()`, and `sketch/sketch.ino` registers `Bridge.provide("draw", ...)`).
4. Note: Board-specific App Lab / Bridge / `Arduino_LED_Matrix` lines (still marked `VERIFY ON BOARD` in code comments) were verified on an Arduino UNO Q during the live demo at MLH Hack Days in Pekanbaru.

## Network Setup Tips

- Connect the Arduino UNO Q and participant phones to the same **local Wi-Fi router** or **mobile hotspot**.
- If the local Wi-Fi has no internet access, **Android** devices may show *"No internet"* and switch back to mobile data; tap **"Stay connected"** (*Tetap terhubung*) so phones can reach the local terminal.

## Limitations & Assumptions

- **Simulated Data:** All 12 Riau regency/city participants (`Peserta 01`–`Peserta 12`), 3 sessions, threshold (`MIN_ATTENDANCE_PERCENT=75`), and `materi_kpdk.txt` are simulated placeholders.
- **Offline vs. Online:** Attendance check-in, virtual/hardware LED updates, and session material downloads work fully offline; Gemini AI summaries and Q&A require internet connectivity (otherwise template fallback is used).
- **Tested on Hardware:** Verified in laptop mock mode and on an Arduino UNO Q during the live demo at MLH Hack Days in Pekanbaru (3rd place). Not yet used in a full KPDK course.

## AI Disclosure

- **Google Gemini API (`google-genai`)** for structured evaluation minutes and material Q&A.
- **Google Antigravity** AI coding assistant used during development.

## Team (DevSquad)

- Muhammad Rayhan Syah
- Indah Purnama sari
