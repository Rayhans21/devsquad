# Catatan Proyek KPDK Terminal

Catatan per 2026-11-30. Hal yang tidak tertulis di README atau PLAN.md.

## Status

- Juara 3 MLH Hack Days in Pekanbaru (tim DevSquad). Demo berjalan di UNO Q milik panitia saat presentasi.
- Hadiah: 1 unit Arduino UNO Q 4GB/32GB, masih segel, untuk berdua.
- Model di kode: `gemini-3.8-flash`, lalu `gemini-3.5-flash`, lalu `gemini-3.5-flash-lite`, lalu template offline.
- API key: `GEMINI_API_KEY` ke `generativelanguage.googleapis.com` (Gemini Developer API, key dari Google AI Studio). Tidak memakai Vertex AI.
- Status submission MLH (tenggat 29 Nov 2026 pukul 16:00 WIB) tidak tercatat. Cek di halaman project MLH.

## Perbaikan 2026-11-30

1. **QR check-in sekarang tampil.** `python/static/qrcode.min.js` sebelumnya hanya berisi teks error dari CDN (64 byte), sehingga `QRCode` tidak terdefinisi dan canvas QR disembunyikan. Diganti dengan bundel browser `qrcode` 1.5.4 (MIT) yang disimpan lokal, jadi tetap jalan offline. Fallback CDN yang salah alamat di `index.html` dihapus. Diuji di Chrome: canvas 224×224 tampil dan hasil pindaiannya adalah URL halaman.
2. **README** tidak lagi menulis "Not Field-Tested". Sekarang tertulis terverifikasi di UNO Q saat demo Hack Days. Komentar `VERIFY ON BOARD` di kode dibiarkan.
3. **Deck** (`..._revisi.pptx`, `..._v2.pptx`, `..._v2.pdf` di `Claude outputs/`): slide 7 sekarang "Gemini 3.8 Flash", dan urutan model di v2 menjadi `gemini-3.8-flash`, lalu `3.5-flash`, lalu `3.5-flash-lite`, lalu template offline.

Berkas deck di `Claude outputs/`:
- `..._revisi.pptx`: desain lama, isi sudah dikoreksi sesuai kode
- `..._v2.pptx` dan `..._v2.pdf`: desain ulang tema gelap gaya terminal, 13 slide

## Deploy Vercel

- Entrypoint: `app.py` di root. Menambahkan `python/` ke `sys.path`, mengimpor `server_local:app`, dan memindahkan database ke `/tmp/kpdk_riau.db` saat variabel `VERCEL` ada.
- Env wajib di Vercel: `GEMINI_API_KEY`, `ADMIN_PASSWORD`. Opsional: `GEMINI_MODEL`, `EVENT_NAME`, `MIN_ATTENDANCE_PERCENT`.
- Status build setelah push `app.py` belum dicek.

Batasan, karena aplikasi didesain untuk board:
- Data presensi di `/tmp` tidak permanen dan tidak dibagi antar instance. Untuk pemakaian sungguhan perlu database eksternal (misalnya Turso atau Postgres).
- Upload materi di tab Admin gagal: kode menulis ke `python/materials`, yang read-only di Vercel.
- Login Admin bisa terputus: token disimpan di memori proses.
- LED tampil sebagai matrix virtual (mode mock).

## DevRelay

- Terpasang di `C:\Users\Rayhan\.devrelay` (versi 0.1.27, update otomatis lewat Task Scheduler).
- Penghubung ke akun MLH dan DEV.to. Tidak menjalankan model AI dan tidak punya kuota token AI.
- Batas yang ada hanya rate limit MLH dan DEV.to ("MLH rate limit exceeded"), cukup dicoba lagi setelah beberapa saat.
- "Kredit" yang dimaksud adalah kredit atau kode promo sponsor event, dicek lewat `list_event_offers`.
- Memasang skill devrelay ke `.claude`, `.gemini`, `.codex`, `.copilot`, dan `.agents`.
- Limit yang terjadi di Antigravity berasal dari kuota model Antigravity, bukan dari DevRelay.

## Lingkungan

- Claude Code CLI belum terpasang di PC Windows (`claude` tidak dikenali di PowerShell 5.1).
- Deploy ke board: `deploy.ps1` (scp ke `arduino@devsquad-unoq.local`, lalu restart app lewat `arduino-app-cli`).
