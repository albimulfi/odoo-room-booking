# Web mahasiswa (`/booking`)

Halaman web satu halaman (SPA) untuk pemohon. Berjalan di domain yang sama dengan Odoo
dan hanya memakai API `/api/v1` (lihat `api.md`), sehingga aturan bisnis sama dengan Odoo.

## Halaman

| Alamat | Isi | Endpoint yang dipakai |
|---|---|---|
| `#/login` | Masuk | `POST /auth/login` |
| `#/` | Beranda: tindakan utama (Cari ruangan, Ruangan kosong sekarang), kegiatan berikutnya dengan Check-in cepat (mulai 15 menit sebelum acara) dan QR di layar, daftar yang perlu perhatian (booking belum diajukan, pengajuan ditolak 14 hari terakhir), ringkasan status, dan jadwal 7 hari ke depan | `GET /bookings`, `POST /bookings/<id>/check-in` |
| `#/rooms` | Cari ruangan (filter tanggal, jam, peserta, tipe, fasilitas) | `GET /rooms`, `/rooms/available`, `/rooms/<id>/slots` |
| `#/rooms/<id>/schedule?week=YYYY-MM-DD` | Jadwal mingguan satu ruangan. Kotak Terisi (sudah disetujui) tidak bisa diklik. Pengajuan yang menunggu persetujuan digabung per jam dengan jumlahnya dan tidak mengunci slot, jadi klik di atasnya tetap membuka formulir booking | `GET /rooms/<id>`, `GET /rooms/<id>/slots` |
| `#/new?room=..&date=..&from=..&to=..&n=..` atau `#/new?again=<id booking>` | Formulir booking baru; `again` menyalin booking lama (tanggal diusulkan minggu berikutnya) | `GET /bookings/<id>`, `GET /rooms/<id>`, `POST /bookings` |
| `#/bookings?state=..&page=..` | Daftar booking saya, dengan filter status | `GET /bookings` |
| `#/bookings/<id>` | Detail, ajukan, batalkan, check-in, kehadiran peserta | `GET /bookings/<id>`, `POST .../submit`, `.../cancel`, `.../check-in`, `GET/POST/DELETE .../attendees` |
| `#/bookings/<id>/display` | Layar proyektor untuk pemohon (lihat bagian di bawah) | `GET /bookings/<id>/qr`, `GET /bookings/<id>/attendees` |
| `#/checkin/<token>` | Check-in peserta lewat QR (wajib login) | `GET /checkin/<token>`, `POST /checkin/<token>` |

### Layar proyektor (`#/bookings/<id>/display`)

Dibuka dari tombol **Tampilkan di layar** pada booking yang sudah disetujui. Halaman ini menampilkan QR check-in
berukuran besar, hitung mundur sampai kode berganti, jumlah peserta hadir, dan nama peserta terbaru (tanpa NIM,
karena layar dilihat semua orang di ruangan). QR diambil ulang saat hitungan habis dan daftar peserta diperbarui tiap
5 detik. Tombol **Layar penuh** memakai Fullscreen API dan meminta layar tetap menyala (Wake Lock, hanya di HTTPS
atau localhost). Pembaruan berhenti otomatis saat halaman ditutup.

## Akun dan hak akses

Mahasiswa masuk sebagai **pengguna portal** (lihat [akun-mahasiswa.md](akun-mahasiswa.md)): mereka tidak punya
backend Odoo. Bila mereka membuka `/web` atau `/`, atau masuk lewat `/web/login`, mereka diarahkan ke `/booking`.
Pengguna internal (dosen, staf) tetap masuk ke backend lewat `/web` dan juga dapat memakai `/booking`.

Mahasiswa portal hanya melihat dan mengubah booking serta peserta miliknya. Ruangan, jadwal terisi (tanpa nama
pemohon), dan jadwal kuliah bersifat umum. Nama pengelola ruangan dan penyetuju ditampilkan ke pemohon. Akun dan
kontak pengguna lain, NIM / NIP, serta booking orang lain tertutup, termasuk bagi panggilan RPC Odoo langsung
(`/web/dataset/call_kw`).

## Struktur berkas (addons/room_booking_web/static/web/)

`api.js` (pemanggil API) → `core.js` (router, tampilan, notifikasi) → `util.js` (tanggal, alamat)
→ `view-*.js` (halaman) → `main.js` (menjalankan aplikasi). Urutannya ditentukan di `index.html`.

## Aturan penting

- Semua teks dari server **wajib** lewat `RB.esc()` sebelum masuk HTML (pencegah XSS).
- Pilihan pencarian disimpan di alamat (`#/rooms?date=...`), jadi F5, tombol Back,
  dan tautan yang dibagikan menghasilkan halaman yang sama.
- Tombol aksi di detail booking ditentukan server (`can_submit`, `can_cancel`, `can_check_in`,
  `can_record_attendance`); web tidak mengulang aturan statusnya.
- Aturan bisnis (bentrok, kapasitas, jam operasional) hanya ada di server; web menampilkan pesannya.
- Cache berkas statis dipatahkan otomatis lewat `?v=` (waktu ubah berkas terbaru).


## Ponsel dan aksesibilitas

- Tata letak responsif; di layar sentuh semua tombol, kolom isian, dan menu setinggi minimal 44 piksel.
- Tautan "Lewati ke konten" muncul saat tombol Tab pertama ditekan.
- Cincin fokus berwarna hijau tua (putih pada bilah atas dan layar proyektor), kontras lebih dari 3:1.
- Setiap pindah halaman, fokus dipindah ke judul halaman dan judul tab ikut berganti; tidak ada wilayah `aria-live` yang membacakan seluruh halaman.
- Pemberitahuan galat diumumkan sebagai peringatan (`role="alert"`), pemberitahuan lain sebagai status.
- Jadwal mingguan dapat difokus dengan Tab dan digulir dengan tombol panah; di ponsel ada petunjuk geser. Pembuatan booking lewat klik pada grid selalu punya jalur pengganti, yaitu tombol "Booking ruangan ini". 
- Keadaan halaman: kerangka abu berdenyut saat memuat (tidak bergerak bila pengguna meminta gerakan dikurangi), keadaan kosong dengan tindakan lanjut, galat per bagian dengan tombol "Coba lagi", dan galat satu halaman dengan judul sesuai jenisnya (tidak ada koneksi, tidak punya akses, tidak ditemukan). "Coba lagi" tidak ditawarkan untuk 403 dan 404. Browser yang offline atau kembali online memunculkan pemberitahuan singkat.
- Kartu ruangan menampilkan lokasi, jam operasional, penanggung jawab, dan maksimal enam fasilitas (sisanya "+N lainnya"); peralatan dan kendaraan tidak menampilkan kapasitas orang. Daftar booking diberi garis berwarna sesuai status. Halaman detail booking memuat kotak status yang menjelaskan kondisi dan langkah berikutnya, dan tombol Batalkan diletakkan paling akhir dengan gaya peringatan.