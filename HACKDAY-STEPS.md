# HACKDAY RUNBOOK: Terminal Presensi & Evaluasi Harian KPDK 2027

> Sabtu, 28 November 2026 · Presentasi **14.30** · Batas submit MLH **16.00 WIB**
> Target tantangan: Best Use of the Google Gemini API · Perangkat: Arduino UNO Q
> Catatan: semua data adalah **simulasi**. Sistem dirancang untuk acara seperti KPDK dan belum diuji di lapangan.

---

## 0. Pembagian kerja

| Orang | Tugas utama |
|---|---|
| **A (Rayhan)** | Menjalankan prompt di Antigravity, memeriksa kode, menjalankan di laptop (mode mock), integrasi akhir, README, submit |
| **B (teman, Kabid Kegiatan)** | Setup board (B1), konten dan skenario (B2), jaringan hotspot (B3), aset presentasi (B4), draf submission (B5) |

Aturan komunikasi: B melaporkan hasil B1 ke A **sebelum 13.30**. Jangan menunggu diminta.

---

## 1. Jadwal

| Jam | A | B |
|---|---|---|
| 13.00–13.10 | Buat `.env`, cek `.gitignore`, tempel prompt ke Antigravity | Mulai B1 (setup board) |
| 13.10–13.50 | Agen membangun M1–M3; A memeriksa hasil dan menjalankan di laptop | B1 selesai (lapor ke A), lanjut B2 (konten) |
| 13.50–14.10 | **Integrasi di board** (bagian 4) | Bantu uji di board, B3 (hotspot) |
| 14.10–14.25 | Final: README, push, cek repo | B4 (screenshot, video), B5 (draf submission) |
| 14.30 | Presentasi | Presentasi |

Jika terlambat: potong tanya-jawab materi dan tombol unduh bahan, pertahankan check-in, LED, dan rekap Gemini.

---

## 2. Tugas A (generate dan integrasi)

1. Di folder proyek buat `.env` berisi `GEMINI_API_KEY=...`. Jangan tempel kunci di chat atau prompt.
2. Pastikan `.env` dan `*.db` tidak ter-commit:
   ```bash
   git ls-files | grep -E "\.env$|\.db$"      # harus kosong
   git check-ignore -v .env                    # harus menunjukkan aturan .gitignore
   ```
   Jika `.env` pernah ter-commit: hapus kunci di AI Studio, buat kunci baru, lalu `git rm --cached .env`.
3. Tempel prompt Antigravity (M1 sampai M3). Biarkan agen bekerja per milestone.
4. Periksa hasil di laptop (mode mock):
   - check-in OK, DUP (ulang), ERR (id salah)
   - `/api/summary`, `/api/led`, `/api/health`
   - `generate-minutes` dengan kunci kosong harus jatuh ke mode cadangan tanpa crash
5. Catat baris berkomentar `VERIFY ON BOARD` untuk diuji di board.
6. Sebelum push: `git status` tidak boleh menampilkan `.env` atau `*.db`. Repo harus **Public**.

---

## 3. Tugas B

### B1. Setup board (prioritas pertama, batasi waktu 25 menit)

Ini pekerjaan non-koding. Langkah persisnya dapat sedikit berbeda menurut versi App Lab, jadi ikuti petunjuk di layar.

1. Pasang **Arduino App Lab** di laptop (dari situs Arduino).
2. Hubungkan UNO Q ke laptop dengan kabel USB-C **yang mendukung data** (bukan kabel khusus pengisi daya). Buka App Lab; board harus muncul.
3. Ikuti penyiapan awal (nama board, kata sandi, Wi-Fi). Sambungkan ke **hotspot HP** yang akan dipakai hari ini.
4. **Jika App Lab menawarkan pembaruan, tunda sampai setelah presentasi**, kecuali board tidak bisa dipakai tanpanya. Pembaruan bisa gagal bila koneksi tidak stabil.
5. Buka contoh bawaan (misalnya *LED Matrix Painter*) dan tekan **Run**. Kalau matrix berubah mengikuti tampilan web, jalur Python → Bridge → MCU **sudah benar**.
6. Buka terminal di App Lab (ikon `>_`) lalu jalankan dan catat hasilnya:
   ```bash
   date                               # jam harus benar (WIB). Jika salah, laporkan.
   df -h                              # catat kapasitas (16GB atau 32GB)
   ip -br a                           # catat alamat IP wlan0
   ls /sys/class/leds                 # catat nama LED (untuk RGB)
   ping -c 2 8.8.8.8                  # cek internet
   curl -sI https://generativelanguage.googleapis.com | head -1   # cek akses Gemini
   ```
7. Tes akses web dari HP atau laptop: buka `http://<IP board>:8000` saat contoh berjalan. Catat apakah terbuka.
8. **Laporkan ke A**: alamat IP, nama LED, hasil `date`, hasil `df -h`, apakah contoh LED berjalan, dan apakah internet serta Gemini terjangkau.
9. **Shutdown aman:** hentikan app di App Lab dulu, baru cabut kabel.

Jika Wi-Fi board tidak terdeteksi atau tidak mau tersambung lebih dari 10 menit, **berhenti**. Beritahu A, lalu demo memakai mode laptop (LED virtual di web) dan rekam video LED board secara terpisah.

### B2. Konten dan skenario (data simulasi)

Tulis dalam berkas teks atau pesan kepada A:

1. **3 sesi KPDK** (judul dan tanggal contoh), misalnya: Pembukaan dan Orientasi, Peran dan Fungsi Dewan Kerja, Perencanaan Program.
2. **Nama dummy 12 peserta**, satu per kabupaten/kota Riau (contoh: "Peserta 01, Pekanbaru"). Jangan memakai nama orang sungguhan.
3. **`materi_kpdk.txt`**: ±1 halaman ringkasan materi dengan judul bagian bernomor (Bagian 1, Bagian 2, ...). Awali dengan baris "CONTOH, ganti dengan materi resmi". Judul bagian yang jelas membuat jawaban Gemini bisa menyebut rujukan.
4. **Satu catatan harian contoh** (5 sampai 8 kalimat) yang memuat 2 keputusan dan 3 tindak lanjut dengan penanggung jawab dan tenggat. Ini bahan demo rekap AI.
5. **Tiga pertanyaan tanya-jawab**: dua yang jawabannya ada di materi, satu yang **tidak** ada (untuk memperlihatkan bahwa AI menolak mengarang).

### B3. Jaringan

1. Aktifkan hotspot HP (nama dan kata sandi sederhana), dan pastikan board, laptop, dan HP lain bisa tersambung.
2. Siapkan QR Wi-Fi atau tulis nama dan kata sandi di kertas untuk demo.
3. Catat langkah "tetap terhubung" untuk Android saat Wi-Fi tidak punya internet (untuk README).

### B4. Aset presentasi

1. Foto board yang menyala (check-in OK, bar progres).
2. Screenshot: Check-in, Dashboard, Rekap AI, Tanya Materi, lencana Online/Offline.
3. Video demo 60 sampai 90 detik sebagai **cadangan** bila demo langsung gagal.

### B5. Draf submission MLH

Salin ke formulir (sesuaikan setelah fitur final):

- **Nama proyek:** KPDK Terminal: offline-first attendance and AI daily evaluation on Arduino UNO Q
- **Deskripsi singkat:**
  > Event organizers in Indonesian Scouting often run camps and courses in places with weak or no internet. KPDK Terminal runs on an Arduino UNO Q: attendees check in from their own phones over a local network, materials are served from the board, and the LED matrix shows live attendance progress. When the board has internet, the Google Gemini API turns attendance data and session notes into a structured daily summary (decisions, follow-up tasks with owners and deadlines) and answers questions grounded in the course material, citing the section it used. All data in this demo is simulated.
- **Teknologi:** Arduino UNO Q (Linux MPU + STM32 MCU via Router Bridge), Arduino App Lab, Python, FastAPI, SQLite, Google Gemini API (`google-genai`, structured JSON output), HTML/JS.
- **Penggunaan AI:** Gemini API (structured output, grounded Q&A with fallback mode); Google Antigravity as AI coding assistant.
- **Tim:** Muhammad Rayhan Syah, Indah Purnama sari.

---

## 4. Integrasi di board (13.50–14.10)

1. A mengimpor atau menyalin proyek ke App Lab (struktur `sketch/` dan `python/`); `.env` berisi kunci dibuat **di board saja**, tidak di-commit.
2. Jalankan sekali dan tunggu `pip install` selesai. Ini butuh internet dan memakan waktu, jadi lakukan sebelum presentasi, bukan saat demo.
3. Periksa baris `VERIFY ON BOARD`: pengiriman 104 byte lewat `Bridge.call("draw", ...)`, nama LED di `/sys/class/leds`.
4. Uji berurutan di board:
   - check-in OK: matrix menampilkan centang, RGB hijau
   - check-in ulang: tanda `=`, RGB kuning
   - id salah: tanda `X`, RGB merah
   - standby: bar progres 13 kolom dan angka hadir bergantian
   - `generate-minutes` online: hasil Gemini tampil, ikon kilau di matrix
   - matikan data seluler hotspot: lencana Offline, hasil cadangan tanpa crash
5. Cek `date` di board sebelum demo supaya timestamp presensi benar.

---

## 5. Skrip demo (3 sampai 4 menit)

1. **Masalah (20 detik):** kursus dan perkemahan sering di lokasi tanpa sinyal; presensi manual, bahan tercecer, rekap lambat.
2. **Check-in (60 detik):** dua peserta check-in dari HP; matrix hijau; tampilkan duplikat (kuning) dan salah (merah); bar progres naik; tombol unduh bahan.
3. **Mode offline (30 detik):** matikan data seluler hotspot. Check-in tetap jalan; tombol Generate memberi hasil cadangan dengan lencana Offline.
4. **Mode online (60 detik):** nyalakan kembali, tekan Generate. Tampilkan ringkasan, keputusan, tindak lanjut (JSON terstruktur). Matrix menampilkan ikon kilau.
5. **Tanya materi (30 detik):** satu pertanyaan yang ada di materi (jawaban menyebut bagian rujukannya), satu yang tidak ada (ditolak dengan sopan).
6. **Penutup (20 detik):** jujur soal batasan: data simulasi, fitur AI butuh internet, belum diuji di lapangan; langkah berikutnya untuk KPDK 2027.

Kalimat inti: presensi dan bahan sesi berjalan mandiri di perangkat kecil ini tanpa internet; Gemini mengubah data dan catatan menjadi rekap terstruktur dan menjawab dari materi; hasilnya terlihat langsung di lampu dan matrix dari seberang ruangan.

---

## 6. Checklist akhir (sebelum 15.30)

- [ ] Repo GitHub **Public**
- [ ] `git ls-files | grep -E "\.env$|\.db$"` kosong; `.env.example` ada tanpa nilai
- [ ] README: masalah, solusi, arsitektur, cara menjalankan (laptop mock dan board), penggunaan Gemini, batasan, pengungkapan AI
- [ ] README hanya mengklaim fitur yang benar-benar berjalan
- [ ] Tidak ada kode atau dokumen internal DKD di repo
- [ ] Screenshot dan video diunggah
- [ ] Draf submission MLH terisi; **submit sebelum 16.00 WIB** (boleh diperbarui kemudian)
- [ ] Kedua anggota tim tercantum di proyek MLH

---

## 7. Pemecahan masalah cepat

| Gejala | Tindakan |
|---|---|
| Board tidak muncul di App Lab | Ganti kabel (harus kabel data) dan port USB; restart App Lab |
| `No Wi-Fi device found` di board | Batasi 10 menit; jika gagal, pakai mode laptop dan video LED terpisah |
| `http://<IP>:8000` tidak terbuka | Pastikan app berjalan, HP dan board di jaringan yang sama, dan hotspot tidak membatasi antarperangkat |
| Matrix tidak berubah | Cek Bridge dengan contoh bawaan lebih dulu; periksa jumlah byte frame (104) |
| RGB tidak menyala | Cek nama di `ls /sys/class/leds`; jalankan dengan izin yang sesuai; jika gagal, andalkan matrix |
| Gemini error atau model tidak ditemukan | Ubah `GEMINI_MODEL` di `.env`; aplikasi harus otomatis mencoba model cadangan dan jatuh ke mode cadangan |
| Gemini lambat saat demo | Tampilkan hasil yang sudah di-cache, jelaskan bahwa ini ketergantungan jaringan |
| Jam di board salah | Hubungkan ke internet sebentar agar sinkron, atau catat bahwa jam mengikuti server |
| Unduh bahan tidak otomatis | Normal: peramban memblokirnya; gunakan tombol "Unduh bahan" |

Selalu **hentikan app di App Lab sebelum mencabut kabel** board.
