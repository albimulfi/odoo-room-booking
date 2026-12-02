# Jadwal kuliah

Jadwal kuliah adalah blokir mingguan berulang pada satu ruangan selama satu semester. Ini bukan booking:
tidak ada pengajuan atau persetujuan, dan jadwal kuliah menutup ruangan pada hari dan jam tersebut untuk
booking kegiatan.

## Data
Menu **Konfigurasi > Jadwal Kuliah** (hanya Admin Fasilitas).

| Kolom | Isi |
|---|---|
| Ruangan | Ruangan yang dipakai kuliah |
| Hari | Senin sampai Minggu |
| Mulai, Selesai | Jam kuliah (zona waktu kampus), mis. 07:30 sampai 09:10 |
| Keterangan | Mata kuliah atau kelas, mis. "Algoritma - A" |
| Berlaku Mulai, Berlaku Sampai | Rentang tanggal semester; jadwal berulang setiap pekan di dalam rentang ini |
| Semester | Label bebas untuk pengelompokan |

## Aturan data
- Jam selesai harus setelah jam mulai, dalam satu hari (00:00 sampai 24:00).
- Tanggal berlaku sampai tidak boleh sebelum tanggal berlaku mulai.
- Dua jadwal aktif tidak boleh bertumpuk pada ruangan, hari, dan rentang tanggal yang sama. Jadwal yang
  berurutan rapat (selesai 09:10, mulai 09:10) diperbolehkan.
- Jadwal yang sudah tidak berlaku diarsipkan, bukan dihapus.

## Pengaruh ke booking
- Booking kegiatan yang jamnya bersinggungan dengan jadwal kuliah ditolak saat diajukan dan saat disetujui.
  Hari dan jam dibaca di zona waktu kampus.
- Bersinggungan sebagian ditolak. Berurutan rapat (kuliah selesai 10:00, booking mulai 10:00) diperbolehkan.
- Jeda persiapan (`room_booking.buffer_minutes`) tidak berlaku untuk jadwal kuliah.
- "Cari Ruangan Kosong" dan `GET /rooms/available` tidak menampilkan ruangan yang sedang dipakai kuliah.
- Kuliah pengganti pun tidak boleh di jam yang terpakai kuliah rutin.
- Menambah jadwal kuliah tidak memeriksa booking yang sudah ada di jam itu. Booking Disetujui yang sudah ada tetap
  berlaku. Isi jadwal semester sebelum booking dibuka.

## Tampilan
Jadwal mingguan di web (`#/rooms/<id>/schedule`) menampilkan jadwal kuliah sebagai blok abu kebiruan
"Jadwal kuliah: <keterangan>", terpisah dari booking kegiatan. Blok itu tidak bisa diklik untuk booking.
API `GET /rooms/<id>/slots` memuatnya sebagai item berstatus `class`. Kalender "Ketersediaan Ruangan" di
backend hanya menampilkan booking.

Impor CSV dan laporan ditambahkan pada langkah berikutnya.