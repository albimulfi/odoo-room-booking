# Panduan deploy RuangIn

Untuk server yang dipakai pengguna sungguhan. Untuk pengembangan di laptop, cukup ikuti README.

## Wajib sebelum dibuka ke pengguna

1. **Kunci server ke satu database dengan `dbfilter`.** Di file konfigurasi Odoo:

   ```
   dbfilter = ^NAMA_DB$
   list_db = False
   ```

   API login memakai database yang dipilih server dan **mengabaikan** `db` kiriman klien. Tanpa `dbfilter` pada server
   yang memiliki lebih dari satu database, login API menjawab `400 no_database`. `list_db = False` menyembunyikan
   daftar database dari halaman pengelola database.
2. **Ganti `admin_passwd`** (kata sandi master Odoo) dengan yang kuat dan jangan dibagikan.
3. **Pakai HTTPS** lewat reverse proxy dan nyalakan `proxy_mode = True`. HTTPS juga syarat browser untuk membaca lokasi
   perangkat, jadi check-in berbasis lokasi hanya berfungsi lewat HTTPS (atau `localhost` saat pengembangan).
4. **Isi parameter sistem `room_booking.public_base_url`** dengan alamat publik, mis. `https://ruangin.kampus.ac.id`,
   supaya tautan dan QR check-in benar di belakang proxy.
5. **Jangan pasang `room_booking_demo`** di database produksi. Modul itu menolak dipasang di database non-demo, dan data
   demo memakai password yang sama untuk semua akun.
6. Periksa parameter sistem `room_booking.timezone` (bawaan `Asia/Jakarta`) dan atur server email keluar (SMTP), karena
   keputusan persetujuan dikirim lewat email.
7. Jadwalkan **cadangan database** dan folder filestore secara berkala.

## Mahasiswa sebagai pengguna portal

- Mahasiswa dibuat sebagai pengguna portal, bukan pengguna internal. Caranya ada di
  [akun-mahasiswa.md](akun-mahasiswa.md).
- Mahasiswa yang membuka `/web` diarahkan ke `/booking`. Tautan **Manage Databases** di halaman login Odoo hanya muncul
  bila `list_db = True`, jadi pastikan `list_db = False` (butir 1 di atas).
- Uji cepat setelah deploy, memakai satu akun mahasiswa:
  1. Masuk di `/booking`: daftar ruangan dan "Booking saya" tampil.
  2. Buka `/web` di sesi yang sama: harus diarahkan kembali ke `/booking`, backend tidak terbuka.
  3. Di konsol browser (F12), panggilan `/web/dataset/call_kw/res.users/search_read` dengan `args: [[]]` hanya
     mengembalikan satu baris (akun itu sendiri), dan filter pada `room_campus_number` ditolak.

## Menjalankan test di server pengembangan

Test API memakai permintaan HTTP sungguhan, jadi selalu sertakan `--db-filter` yang cocok dengan database test
(lihat README).


## Memperbarui modul

Versi berkas web (`?v=` pada JS dan CSS di `/booking`) dihitung sekali saat server mulai. Setelah memperbarui
modul, jalankan `-u room_booking_web` lalu **restart server**, supaya browser pengguna mengambil berkas baru.
Pada mode dev (`--dev`) versi dihitung ulang tiap permintaan.