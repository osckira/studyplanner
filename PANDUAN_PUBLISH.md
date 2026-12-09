# Panduan Publish & Update Study Planner ke PythonAnywhere (Akun Gratis)

Panduan ini ditulis langkah demi langkah agar pemula pun bisa meng-online-kan **Study Planner Multi-User** di [PythonAnywhere](https://www.pythonanywhere.com/) (`https://osckira.pythonanywhere.com/`) dengan aman dan data permanen.

---

## Struktur Project Terbaru

```text
study planner/
├── app.py                 # Entrypoint & konfigurasi aplikasi Flask
├── config.py              # Konfigurasi SECRET_KEY, SQLite, Cookie & SMTP
├── models.py              # Model database SQLAlchemy (users, tasks, schedules, dll.)
├── database.py            # Inisialisasi DB & migrasi otomatis data lama
├── utils.py               # Helper validasi, format tanggal & SMTP email
├── wsgi.py                # Entrypoint WSGI standar untuk PythonAnywhere
├── requirements.txt       # Daftar library Python yang wajib diinstall
├── .env.example           # Contoh file environment variable
├── routes/
│   ├── auth.py            # Route login, daftar, lupa/reset password, bantuan
│   └── planner.py         # Route dashboard, jadwal, tugas, target, kalender, riwayat
├── static/
│   ├── css/animations.css # Animasi halus UI
│   └── js/
│       ├── app.js         # Interaksi modal, toast, AJAX & animasi progress
│       └── auth.js        # Validasi real-time form login/daftar/reset
└── templates/             # Semua file HTML (termasuk partials/, auth, dan halaman utama)
```

---

## Langkah A: Upload / Update Kode ke PythonAnywhere

Pilih **salah satu** dari 3 cara berikut (Cara 1 paling mudah bagi pemula):

### Cara 1: Upload File/ZIP lewat Menu Files
1. Di laptop, kompres file project menjadi file `.zip` (sertakan `app.py`, `config.py`, `models.py`, `database.py`, `utils.py`, `wsgi.py`, `requirements.txt`, folder `routes/`, folder `templates/`, dan folder `static/`).
   - **Penting:** Jika ingin membawa database lama dari laptop, sertakan `study_planner.db`. Namun jika di PythonAnywhere sudah ada `study_planner.db` yang dipakai online, **jangan timpa** file `.db` yang ada di server!
2. Login ke PythonAnywhere $\rightarrow$ buka tab **Files** $\rightarrow$ masuk ke folder `/home/osckira/mysite` (sesuaikan dengan username Anda).
3. Klik **Upload a file** dan upload file `.zip` tersebut.
4. Klik **Open Bash console here** (ada di halaman Files), lalu ekstrak zip:
   ```bash
   cd ~/mysite
   unzip -o study_planner.zip
   ```

### Cara 2: Pakai Git Clone / Pull (Jika Kode Ada di GitHub)
Di **Bash console** PythonAnywhere:
```bash
cd ~
git clone https://github.com/USERNAME/REPO_KAMU.git mysite
# Atau jika folder mysite sudah ada dan terhubung ke Git:
cd ~/mysite
git pull origin main
```

---

## Langkah B: Membuat Virtualenv & Install `requirements.txt`

Agar versi library (`Flask-SQLAlchemy`, `Flask-Login`, `Flask-WTF`, dll.) terpisah rapi dan tidak error, buat **Virtual Environment** di **Bash console**:

```bash
cd ~/mysite
mkvirtualenv studyplanner-env --python=/usr/bin/python3.10
pip install -r requirements.txt
```

*(Jika muncul error `mkvirtualenv: command not found`, gunakan cara standar ini:)*
```bash
cd ~/mysite
python3.10 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Pastikan semua library terinstall tanpa error merah.

---

## Langkah C: Mengatur Tab Web (Source Code, WSGI, Virtualenv, Static Files)

1. Buka tab **Web** di dashboard PythonAnywhere.
2. Scroll ke bagian **Code**:
   - **Source code**: `/home/osckira/mysite`
   - **Working directory**: `/home/osckira/mysite`
3. Klik link biru di sebelah **WSGI configuration file** (misal `/var/www/osckira_pythonanywhere_com_wsgi.py`), hapus isinya dan ganti dengan kode berikut:

   ```python
   import os
   import sys

   path = '/home/osckira/mysite'
   if path not in sys.path:
       sys.path.insert(0, path)

   # Muat file .env jika ada
   from dotenv import load_dotenv
   load_dotenv(os.path.join(path, '.env'))

   from wsgi import application
   ```
   Klik **Save** di pojok kanan atas, lalu kembali ke tab **Web**.

4. Scroll ke bagian **Virtualenv**:
   - Masukkan path virtualenv yang Anda buat di Langkah B:
     - Jika pakai `mkvirtualenv`: `/home/osckira/.virtualenvs/studyplanner-env`
     - Jika pakai `python3.10 -m venv venv`: `/home/osckira/mysite/venv`
5. Scroll ke bagian **Static files**:
   - Klik **Enter URL** $\rightarrow$ ketik `/static/`
   - Klik **Enter path** $\rightarrow$ ketik `/home/osckira/mysite/static`
   - Tekan Enter / ikon centang agar tersimpan. Ini memastikan `animations.css`, `app.js`, dan `auth.js` dimuat cepat oleh server.

---

## Langkah D: Mengatur `SECRET_KEY`, Environment Variable & Inisialisasi Database

**Jangan pernah menaruh `SECRET_KEY` asli di dalam kode yang di-upload ke publik.** Simpan di file `.env` di folder `/home/osckira/mysite/.env`:

1. Di **Bash console**, buat kunci acak yang kuat:
   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```
2. Salin hasil string acak tersebut, lalu buat file `.env`:
   ```bash
   cd ~/mysite
   cat << 'EOF' > .env
   SECRET_KEY=TEMPEL_STRING_ACAK_DI_SINI
   SESSION_COOKIE_SECURE=true
   MAIL_SERVER=smtp.gmail.com
   MAIL_PORT=587
   MAIL_USE_TLS=true
   MAIL_USERNAME=
   MAIL_PASSWORD=
   EOF
   ```
   *(Catatan tentang **Email Lupa Password** di akun gratis PythonAnywhere: Akun gratis memblokir server SMTP pihak ketiga kecuali **Gmail**. Jika ingin kirim email otomatis aktif, aktifkan Verifikasi 2 Langkah di akun Google Anda, buat **App Password** 16 digit di pengaturan keamanan Google, lalu isi `MAIL_USERNAME` dengan email Gmail Anda dan `MAIL_PASSWORD` dengan 16 digit App Password tersebut. Jika dikosongkan, aplikasi otomatis memakai **mode fallback** yang aman).*

3. **Inisialisasi / Migrasi Database Otomatis:**
   Jalankan perintah berikut di Bash console:
   ```bash
   cd ~/mysite
   source venv/bin/activate   # atau workon studyplanner-env
   python -c "from app import create_app; create_app(); print('Database siap!')"
   ```
   - Jika sebelumnya sudah ada data jadwal & tugas lama di `study_planner.db`, struktur tabel otomatis diperbarui tanpa menghapus data lama.
   - Akun pertama yang Anda daftarkan nanti akan otomatis mewarisi data lama tersebut.

---

## Langkah E: Klik Reload & Cek Error Log Jika Gagal

1. Buka tab **Web**.
2. Klik tombol hijau besar **Reload osckira.pythonanywhere.com**.
3. Buka `https://osckira.pythonanywhere.com/` di browser.
4. **Jika muncul `Something went wrong` atau `Internal Server Error`:**
   - Di tab **Web**, scroll ke bagian **Log files**.
   - Klik **Error log** (yang paling atas), lalu scroll ke baris paling bawah.
   - Biasanya penyebab paling umum adalah:
     - Path di WSGI file salah (typo username/folder).
     - Path Virtualenv belum diisi atau ada package di `requirements.txt` yang belum terinstall.
     - Salah ketik nama folder `templates` (harus pakai huruf `s`).

---

## Langkah F: Perpanjangan Akun Gratis & Alternatif Hosting

- **Aturan Akun Gratis PythonAnywhere:**
  Akun gratis mewajibkan Anda menekan tombol perpanjangan secara manual berkala (sekitar **1–3 bulan sekali**, sesuai masa aktif yang tampil di tab Web).
  - Caranya: Login ke PythonAnywhere $\rightarrow$ buka tab **Web** $\rightarrow$ klik tombol **"Run until 3 months from today"**. Jika lupa diklik, web akan dinonaktifkan sementara sampai Anda mengkliknya lagi (data tidak hilang).
- **Alternatif Hosting Lain Tanpa Perpanjangan Bulanan Manual:**
  - **Oracle Cloud Always Free VPS** (VM gratis permanen, namun butuh setup Linux manual).
  - **Fly.io** / **Railway** / **Koyeb** (mendukung deployment via GitHub/Docker, perhatikan kuota gratis dan kebijakan kartu verifikasi masing-masing penyedia).
  - **Hugging Face Spaces (Docker)** (gratis untuk demo aplikasi web Python + SQLite dengan konfigurasi Docker sederhana).

---

## Langkah G: Backup & Restore Database SQLite (`study_planner.db`)

Karena seluruh data akun, jadwal, tugas, target harian, sesi belajar, dan riwayat aktivitas tersimpan dalam satu file `study_planner.db`, proses backup sangat mudah:

### Backup (Unduh Cadangan)
1. Buka tab **Files** di PythonAnywhere $\rightarrow$ masuk ke `/home/osckira/mysite`.
2. Klik ikon **Download** (panah ke bawah) di sebelah kanan file `study_planner.db`.
3. Simpan file tersebut di Google Drive atau folder aman di laptop Anda (disarankan rutin seminggu sekali).

### Restore (Mengembalikan Cadangan)
1. Jika terjadi masalah pada data, buka tab **Files** $\rightarrow$ `/home/osckira/mysite`.
2. Upload file `study_planner.db` hasil backup Anda (akan menimpa file yang rusak).
3. Buka tab **Web** $\rightarrow$ klik tombol hijau **Reload**.

---

## Langkah H: Checklist Pengujian Setelah Publish

Lakukan semua pengecekan berikut di situs live Anda (`https://osckira.pythonanywhere.com/`):

- [ ] **Akses tanpa login:** Buka halaman `/`, `/tasks`, `/schedules`, `/calendar`, `/activity-logs` di jendela Incognito $\rightarrow$ harus otomatis diarahkan ke `/login?next=...`.
- [ ] **Daftar 2 akun berbeda:**
  - Daftar **Akun 1** (misal dengan email + nomor HP) $\rightarrow$ cek apakah data jadwal/tugas lama otomatis masuk ke Akun 1 (jika sebelumnya sudah ada data lama).
  - Logout, lalu daftar **Akun 2** dengan email lain $\rightarrow$ pastikan Akun 2 melihat halaman dashboard yang masih kosong (data Akun 1 tidak bocor).
- [ ] **Uji dari 2 browser berbeda:** Login Akun 1 di Chrome dan Akun 2 di Edge/HP. Tambah tugas baru di Akun 1, refresh Akun 2 $\rightarrow$ pastikan data tidak tercampur.
- [ ] **Uji persistensi data:** Klik tombol **Reload** di tab Web PythonAnywhere (atau tutup browser lalu buka lagi) $\rightarrow$ login kembali dan pastikan semua data tugas, jadwal, dan riwayat aktivitas masih ada.
- [ ] **Uji parameter `?next=`:** Saat kondisi logout, akses langsung `/tasks` $\rightarrow$ diarahkan ke `/login?next=/tasks` $\rightarrow$ setelah login harus langsung masuk ke `/tasks`.
- [ ] **Uji Lupa Password:** Buka `/forgot-password`, masukkan email akun $\rightarrow$ uji pengiriman email (atau buka tautan mode fallback) $\rightarrow$ buat password baru $\rightarrow$ login dengan password baru (tautan lama tidak bisa dipakai ulang).
- [ ] **Uji Batas Percobaan Login:** Coba login dengan password salah sebanyak **5 kali** berturut-turut $\rightarrow$ pastikan muncul pesan terkunci sementara dan tidak bisa mencoba lagi sampai masa tunggu berakhir.
- [ ] **Uji Animasi & Responsivitas:** Buka di layar desktop (panel mockup tablet kanan tampil dan melayang halus) dan di layar HP (panel mockup tersembunyi, layout 1 kolom rapi).
