# Panduan Wireframe & UI Layout: Study Planner Web App

Dokumen ini berisi spesifikasi layout, tata letak elemen visual (wireframe), hierarki tipografi, dan komponen interaktif untuk mempermudah Anda mendesain langsung di **Figma**.

---

## 1. Design System & Spesifikasi Global

| Kategori | Rekomendasi Figma | Nilai / Style |
| :--- | :--- | :--- |
| **Grid System** | 12-Column Desktop Grid | Margin: `80px`, Gutter: `20px`, Max-width: `1200px` |
| **Primary Color** | Indigo Accent | `#4F46E5` (Indigo-600) |
| **Secondary Color** | Violet Tone | `#7C3AED` (Violet-600) |
| **Neutral Colors** | Slate Background & Text | Background: `#F8FAFC`, Surface/Card: `#FFFFFF`, Border: `#E2E8F0`, Text: `#1E293B` |
| **State Colors** | Warning, Danger, Success | Amber: `#F59E0B`, Rose: `#EF4444`, Emerald: `#10B981` |
| **Typography** | Inter / System-UI | Heading: Bold 20–28px, Subheading: SemiBold 14–16px, Body: Regular 13–14px, Caption: 11–12px |
| **Border Radius** | Rounded Corners | Cards: `16px` (`rounded-2xl`), Buttons & Inputs: `8px` (`rounded-lg`) |

---

## 2. Struktur Layar (Frame Figma)

### Frame 1: Dashboard Utama (`1440 x 1024`)
- **Header Navigation Bar (`H: 64px`)**:
  - Logo & Judul: Icon buku + text "Study Planner"
  - Center Navigation: Dashboard (active state), Jadwal Jam, Tugas & Deadline, Kalender
  - Right Action: Button "+ Catat Sesi Belajar"
- **Hero Welcome Banner (`H: 140px`)**:
  - Badge: "Semangat Belajar Hari Ini"
  - Heading: "Rencana Belajar Kamu" + Tanggal dinamis
  - Right Buttons: "Atur Jadwal" (outline/glass) & "+ Tugas Baru" (solid white)
- **Urgent Notification Banner (`H: 60px`)**:
  - Icon peringatan (kuning/amber) + daftar tugas yang mendekati deadline (hari ini/besok)
- **Top Metric Cards (3 Kolom)**:
  1. *Target Harian*: Angka `2/3`, Progress bar percentage, subtitle status
  2. *Status Tugas*: Angka `3/5`, Progress bar hijau, subtitle sisa tugas
  3. *Jam Belajar Mingguan*: Angka `4.8 Jam`, Mini Bar Chart 7 hari, link "+ Catat Jam"
- **Main Section (2 Kolom 7:5)**:
  - *Kolom Kiri (7)*:
    - Card Jadwal Hari Ini: List kartu sesi jam (contoh: `08:00 - 10:00 Matematika Dasar`)
    - Card Target Harian: Checkbox list target harian interaktif + tombol "+ Tambah Target"
  - *Kolom Kanan (5)*:
    - Card Tugas Mendatang: 5 tugas teratas dengan badge prioritas (Tinggi/Sedang) & tanggal
    - Card Grafik Mingguan: Progress bar per hari (Senin - Minggu) dan rekap mata kuliah teratas

---

### Frame 2: Jadwal Belajar Per Hari & Jam (`1440 x 1024`)
- **Page Header**: Judul halaman + tombol "+ Tambah Jadwal Baru"
- **Weekly Schedule Grid (4 Kolom / 7 Cards Hari)**:
  - Setiap card mewakili 1 hari: **Senin, Selasa, Rabu, Kamis, Jumat, Sabtu, Minggu**
  - Header Card: Nama hari + badge jumlah sesi
  - Body Card: List card sesi belajar dengan format:
    - Jam: `HH:MM - HH:MM` (badge font mono)
    - Subjek / Mata Kuliah (Font bold)
    - Topik pembahasan & catatan modul
    - Tombol aksi hapus
  - Card Footer: Tombol dashed/flat `+ Tambah di [Hari]`

---

### Frame 3: Daftar Tugas & Deadline (`1440 x 1024`)
- **Header**: Judul & tombol "+ Tambah Tugas Baru"
- **Filter Tabs**: Tab "Semua Tugas", "Belum Selesai", "Selesai"
- **Task List Table / Cards**:
  - Checkbox toggle selesai/belum selesai
  - Judul tugas (strikethrough jika selesai)
  - Badge Mata Kuliah
  - Badge Batas Waktu (Merah jika deadline hari ini / lewat)
  - Tag Prioritas (Tinggi / Sedang / Rendah)
  - Tombol hapus tugas

---

### Frame 4: Kalender Sederhana & Pengingat (`1440 x 1024`)
- **Calendar Header**: Navigasi bulan (`< Bulan Tahun >`) & tombol "Hari Ini"
- **7-Column Calendar Grid**:
  - Kolom Hari: Senin s/d Minggu
  - Date Cell:
    - Angka tanggal (lingkaran penanda jika hari ini)
    - Chip item: Deadline tugas (berwarna merah jika belum selesai, hijau jika selesai)
    - Chip ringkas: Jumlah sesi jadwal belajar di hari tersebut
- **Bottom Legend / Catatan**: Petunjuk arti warna penanda kalender.

---

## 3. Komponen Modal (Overlay Popup)
1. **Modal Tambah Tugas**: Input Judul, Subjek, Date Picker Deadline, Dropdown Prioritas.
2. **Modal Tambah Jadwal**: Dropdown Hari, Input Jam Mulai & Selesai, Input Subjek & Catatan.
3. **Modal Catat Sesi**: Input Subjek, Durasi (Menit), Tanggal, Catatan belajar.
