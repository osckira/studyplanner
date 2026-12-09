# Study Planner (Flask)

Aplikasi web Study Planner multi-user berbasis Flask dan SQLite untuk menyusun jadwal belajar, daftar tugas, target harian, kalender deadline, dan progress belajar mingguan.

## Fitur Utama

- Sistem akun multi-user (daftar, login email/nomor HP, lupa & reset password, riwayat aktivitas, proteksi CSRF, dan pembatasan login gagal).
- Jadwal belajar rutin per hari dan jam (Senin - Minggu).
- Daftar tugas, deadline, prioritas, filter status, dan edit tugas.
- Target belajar harian dengan checklist dan animasi progress.
- Kalender bulanan sederhana dengan penanda deadline dan jadwal.
- Pencatatan sesi belajar dan rekap progress 7 hari terakhir.

## Struktur Folder

```text
study planner/
├── app.py                 # Entrypoint & konfigurasi Flask
├── config.py              # Pengaturan environment & SQLite
├── models.py              # Model database SQLAlchemy
├── database.py            # Inisialisasi & migrasi data lama
├── utils.py               # Helper validasi, format tanggal & SMTP
├── wsgi.py                # Entrypoint WSGI untuk PythonAnywhere
├── requirements.txt       # Daftar library Python
├── routes/
│   ├── auth.py            # Route login, daftar, lupa/reset password, bantuan
│   └── planner.py         # Route dashboard, jadwal, tugas, target, kalender, riwayat
├── static/
│   ├── css/animations.css
│   └── js/
│       ├── app.js
│       └── auth.js
└── templates/
    ├── partials/          # Komponen HTML bersama
    └── ...                # Halaman aplikasi & autentikasi
```

## Cara Menjalankan Lokal

1. Pasang dependensi:
   ```powershell
   py -m pip install -r requirements.txt
   ```
2. Jalankan aplikasi:
   ```powershell
   py app.py
   ```
3. Buka `http://127.0.0.1:5000` di browser.

Untuk panduan deploy ke PythonAnywhere, lihat `PANDUAN_PUBLISH.md`.
