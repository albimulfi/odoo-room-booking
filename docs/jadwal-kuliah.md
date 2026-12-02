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

Pengaruh jadwal kuliah ke booking, jadwal mingguan, dan laporan ditambahkan pada langkah berikutnya.