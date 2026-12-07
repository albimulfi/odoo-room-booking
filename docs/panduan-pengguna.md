# Panduan Pengguna RuangIn

Panduan singkat menurut peran. Untuk aturan lengkap lihat [alur proses kampus](alur-proses-kampus.md),
untuk tampilan web lihat [web.md](web.md), dan untuk pengelolaan akun lihat [akun-mahasiswa.md](akun-mahasiswa.md).

## Siapa memakai apa

| Peran | Alamat | Yang dilakukan |
|---|---|---|
| Mahasiswa | `/booking` | Mencari ruangan, mengajukan booking, check-in, mencatat kehadiran peserta |
| Dosen dan staf | `/booking` dan `/web` | Sama seperti mahasiswa |
| Pengelola ruangan | `/web` | Menyetujui atau menolak pengajuan untuk ruangan yang dikelolanya |
| Admin Fasilitas | `/web` | Mengelola ruangan, jadwal kuliah, akun, pengaturan, laporan, dan dashboard |

Mahasiswa yang membuka `/web` otomatis diarahkan kembali ke `/booking`.

## Mahasiswa, dosen, dan staf

### Masuk dan keluar
1. Buka `/booking`, masukkan email dan password, lalu klik Masuk.
2. Klik Keluar di kanan atas bila selesai, terutama di perangkat bersama.

### Mencari ruangan
1. Buka menu Ruangan.
2. Isi tanggal, jam mulai, jam selesai, dan kapasitas bila perlu, lalu klik Cari.
3. Hanya ruangan yang kosong pada waktu itu yang tampil. Klik nama ruangan untuk melihat jadwal mingguannya.

Di jadwal mingguan, blok Jadwal kuliah dan booking yang sudah Disetujui menandai slot terisi.
Pengajuan yang masih menunggu tidak mengunci slot.

### Mengajukan booking
1. Pilih ruangan, tanggal, jam, tujuan, dan jumlah peserta. Pilih organisasi bila atas nama organisasi.
2. Klik Ajukan. Status menjadi Diajukan dan menunggu pengelola ruangan.

Pengajuan ditolak otomatis bila:
- ruangan sudah Disetujui untuk orang lain pada jam itu, atau dipakai kuliah;
- jam di luar jam operasional ruangan, atau tanggal sudah lewat;
- jumlah peserta melebihi kapasitas;
- pengajuan bulan itu sudah mencapai batas (bawaan 3 per bulan kegiatan);
- Anda tercatat tidak hadir 3 kali dalam 30 hari;
- ruangan belum punya pengelola aktif.

### Memantau dan membatalkan
- Menu Booking menampilkan semua booking Anda dengan status Diajukan, Disetujui, Ditolak, atau Dibatalkan.
- Booking Ditolak menampilkan alasan dari pengelola dan tombol Ajukan ulang.
- Batalkan hanya tersedia sebelum booking berlangsung.
- Tambah ke kalender mengunduh berkas ics ke aplikasi kalender Anda.

### Check-in dan kehadiran
1. Check-in pemohon dibuka 15 menit sebelum mulai (nilai bawaan; Admin dapat mengubahnya).
   Tombol ada di Beranda pada kartu Kegiatan berikutnya dan di detail booking.
2. Pada booking yang berlangsung, buka panel Kehadiran. Tampilkan kode QR (atau layar proyektor)
   agar peserta memindainya. Kode berganti tiap 60 detik, jadi foto lama tidak berlaku.
3. Peserta memindai dengan ponsel, login dengan akunnya sendiri, dan kehadirannya tercatat satu kali.
4. Pemohon juga dapat menambah peserta secara manual dengan nama dan NIM atau NIP.

Kehadiran tidak dapat melebihi kapasitas ruangan. Pada ruangan yang mengaktifkan pemeriksaan lokasi,
peserta harus berada di dekat ruangan; lokasi tidak disimpan.

## Pengelola ruangan

1. Masuk ke `/web`, buka Perlu Persetujuan. Hanya pengajuan untuk ruangan Anda yang tampil.
2. Buka satu pengajuan. Bila tampil peringatan ada pengajuan bersaing, periksa pesaingnya terlebih dahulu.
3. Klik Setujui, atau Tolak dengan alasan (wajib). Alasan akan terlihat oleh pemohon.
4. Saat satu pengajuan disetujui, pengajuan lain yang bentrok pada slot itu otomatis ditolak.
5. Anda dapat membatalkan atau mengembalikan ke Draft booking pada ruangan Anda; pengelola ruangan lain tidak bisa.

Persetujuan di web `/booking` belum tersedia; semuanya dikerjakan di `/web`.

## Admin Fasilitas

### Ruangan dan pengelola
- Konfigurasi, Ruangan: ubah kapasitas, jam operasional, fasilitas, dan pengelola (minimal satu pengelola aktif per ruangan).
- Pemeriksaan lokasi per ruangan bersifat opsional (lintang, bujur, radius); bawaan mati.

### Jadwal kuliah
- Konfigurasi, Jadwal Kuliah: tambah jadwal mingguan per ruangan per semester, atau impor CSV
  (semua baris masuk atau tidak sama sekali; kesalahan ditampilkan per baris).
- Jadwal kuliah mengunci slot tanpa persetujuan. Menambahnya tidak memeriksa booking yang sudah ada pada jam itu.
  Lihat [jadwal-kuliah.md](jadwal-kuliah.md).

### Akun
- Aksi Jadikan mahasiswa portal mengubah akun mahasiswa menjadi akun portal (hanya melihat data sendiri).
  Akun dosen, staf, pengelola, dan administrator tidak diubah. Lihat [akun-mahasiswa.md](akun-mahasiswa.md).

### Pengaturan
Parameter sistem (Pengaturan, Parameter Sistem) dengan awalan `room_booking.`:

| Parameter | Fungsi | Bawaan |
|---|---|---|
| `max_monthly_requests` | Batas pengajuan per pemohon per bulan kegiatan (0 = tanpa batas) | 3 |
| `buffer_minutes` | Jeda persiapan antar booking | 0 |
| `checkin_early_minutes` | Menit sebelum mulai saat check-in dibuka | 15 |
| `qr_rotation_seconds` | Lama satu kode QR berlaku | 60 |
| `timezone` | Zona waktu kampus | lihat [deploy.md](deploy.md) |

### Dashboard dan laporan
- Dashboard menampilkan kondisi hari ini, okupansi ruangan, jam kuliah, pemakaian per jenis pemohon,
  dan peminjaman peralatan dan kendaraan (dihitung terpisah dari ruangan).
- Laporan bulanan PDF dicetak dari menu Laporan. Lihat [dashboard.md](dashboard.md).

## Pertanyaan yang sering muncul

- **Tidak bisa mengajukan booking baru.** Periksa batas pengajuan bulanan dan catatan tidak hadir. Pesan galat menyebut penyebabnya.
- **Email keputusan tidak masuk.** Pastikan server email keluar sudah diatur ([deploy.md](deploy.md)); status tetap terlihat di aplikasi.
- **Check-in ditolak.** Jendela check-in baru dibuka beberapa menit sebelum mulai, dan hanya pemohon yang dapat check-in.
- **Peserta tidak bisa memindai QR.** Pastikan peserta login dengan akun yang memiliki NIM atau NIP, dan kode belum kedaluwarsa (tampilan di layar berganti otomatis).