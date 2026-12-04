# Dashboard reservasi ruangan (`room_booking_dashboard`)

Halaman ringkasan untuk **Approver** dan **Admin Fasilitas**. Menu: Reservasi Ruangan → Dashboard.
Modul ini bergantung pada `room_booking` dan tidak mengubah datanya (hanya membaca).

## Cara kerja

Komponen OWL (`static/src/js/dashboard.js`) memanggil satu method server,
`room.booking.board.get_data(period)`, dan menampilkan hasilnya. Semua rumus ada di server,
dan hak akses dicek di sana: pengguna selain Approver dan Admin Fasilitas mendapat `AccessError`.
Periode yang tersedia: `month` (bulan ini) dan `last_month` (bulan lalu), menurut zona waktu kampus.

get_data ikut mengirim period.date_from dan period.date_to untuk tombol laporan. Membuka dashboard atau mengganti periodenya tidak menulis apa pun ke database: angka "saat ini" dihitung dengan record virtual (`new()`), dan rata-rata keterisian kapasitas dihitung database lewat `_read_group`. 
Menu **Kondisi Hari Ini** (formulir) memakai ulang satu record sementara milik pengguna, karena angkanya dihitung ulang setiap dibaca; Odoo menghapus record sementara yang lama secara otomatis.

## Arti tiap angka

**Saat ini** (tidak terpengaruh periode; memakai ulang rumus menu *Kondisi Hari Ini*)

| Kartu | Definisi |
|---|---|
| Booking hari ini | Booking berstatus Diajukan, Disetujui, Selesai, atau Tidak hadir yang mulai hari ini |
| Sedang berlangsung | Booking Disetujui yang waktunya mencakup sekarang |
| Perlu diproses | Booking Diajukan pada ruangan yang dikelola pengguna ini atau tanpa pengelola |
| Okupansi hari ini | Jam terpakai (Disetujui dan Selesai hari ini) dibagi total jam buka semua ruangan aktif |

**Periode** (berdasarkan tanggal mulai booking)

| Kartu / panel | Definisi                                                                                                                                                                                                                                                            |
|---|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Total booking | Semua booking selain Draft                                                                                                                                                                                                                                          |
| Tingkat kehadiran | Selesai dibagi (Selesai + Tidak hadir); "-" bila belum ada yang berlangsung                                                                                                                                                                                         |
| Tidak hadir | Jumlah booking berstatus Tidak hadir                                                                                                                                                                                                                                |
| Keterisian kapasitas | Rata-rata peserta dibagi kapasitas ruangan, untuk booking Disetujui dan Selesai. Booking Selesai memakai jumlah peserta yang tercatat hadir bila ada, selain itu memakai jumlah terdaftar                                                                           |
| Ruangan paling sering dipakai | Lima ruangan teratas menurut jam terpakai (Disetujui dan Selesai)                                                                                                                                                                                                   |
| Status booking | Jumlah booking per status                                                                                                                                                                                                                                           |
| Antrean persetujuan | Lima booking Diajukan dengan jadwal paling dekat                                                                                                                                                                                                                    |
| Pemakaian per jenis pemohon	 | Jam dan jumlah booking Disetujui dan Selesai menurut Jenis Pengguna Kampus pemohon (Mahasiswa, Dosen, Staf; "Lainnya" bila belum diisi) dan Jenis pemohon dicatat saat booking diajukan, jadi laporan lama tidak berubah bila akun pemohon kemudian berganti jenis. |
| Organisasi / unit paling aktif	 | Lima organisasi atau unit teratas menurut jam terpakai (Disetujui dan Selesai); booking tanpa organisasi tidak ikut                                                                                                                                                 |
| Tombol Laporan bulanan (PDF) | Membuka wizard laporan dengan periode yang sedang dipilih; untuk "Bulan ini" sampai hari ini                                                                                                                                                                        |

## Pengujian

```
python odoo-bin -c odoo_room.CONF -d <db_test> --db-filter='^<db_test>$' -u room_booking_dashboard \
  --test-tags /room_booking_dashboard --stop-after-init
```

Test mencakup rumus angka (`test_board.py`) dan keberadaan menu, hak akses menu, serta berkas aset (`test_menu.py`).
Tampilan OWL diuji manual.

setelah JS, XML, atau SCSS dashboard diubah, bundel aset dibangun ulang pada test berikutnya
(sekitar 20 detik). Bila itu bertepatan dengan test HTTP pertama, `setUpClass` dapat gagal sesaat dengan
`no results to fetch`. Jalankan test modul dashboard terlebih dulu (cepat) agar aset terbangun,
lalu jalankan test lengkap.
> **Catatan:** jalankan test dengan `--http-port=8099`. Jika server dev sedang berjalan di port 8083,
> request HTTP dari test bisa dijawab server itu (database lain), sehingga test login API gagal
> dengan `401 invalid_credentials`.


## Jam kuliah rutin
Jadwal kuliah (Konfigurasi > Jadwal Kuliah) dihitung terpisah dari booking kegiatan dan tidak masuk ke
total booking, jam terpakai, maupun okupansi booking.
- **Okupansi kuliah hari ini** = jam kuliah hari ini dibagi jumlah jam buka semua ruangan aktif (penyebut
  yang sama dengan Okupansi hari ini).
- **Jam kuliah rutin** pada kartu periode = total jam kuliah dalam periode terpilih. Untuk bulan berjalan,
  dihitung sampai akhir hari ini.
- Laporan bulanan PDF memuat baris "Jam kuliah rutin (terpisah dari booking)" di ringkasan.


## Ruangan dan barang

Tipe **Peralatan** dan **Kendaraan** adalah barang: dipinjam, bukan ditempati. Semua tipe lain adalah ruangan.

- **Okupansi** (hari ini dan jam kuliah) hanya menghitung ruangan: jam ruangan terpakai dibagi jam buka semua ruangan aktif.
- **Barang** dihitung sebagai jumlah peminjaman (booking Disetujui dan Selesai): `now.item_loans` (hari ini), `stats.item_loans` (periode), dan `items` (barang paling sering dipinjam).
- Panel ruangan paling sering dipakai, keterisian kapasitas, serta jam per jenis pemohon dan per organisasi hanya menghitung jam ruangan, supaya jam peminjaman barang tidak tercampur dengan jam ruangan.
- Daftar tipe yang dianggap barang ada di `ITEM_ROOM_TYPES` pada `room_booking/models/room_room.py`. 
- Di tampilan, barang muncul sebagai kartu **Peminjaman barang hari ini** dan **Peminjaman barang** (periode), serta panel **Peralatan dan kendaraan paling sering dipinjam** (jumlah peminjaman, bukan jam).
- **Laporan bulanan PDF** mengikuti aturan yang sama. Tabel per ruangan memuat kolom **Jam kuliah**. Ruangan yang hanya dipakai kuliah tampil dengan catatan "Hanya dipakai kuliah rutin", dan daftar "Tidak dipakai sama sekali" hanya memuat ruangan tanpa booking dan tanpa jam kuliah. Peralatan dan kendaraan punya bagian sendiri (jumlah peminjaman dan daftar yang tidak pernah dipinjam). Jam ruangan terpakai dan jam tersibuk hanya menghitung ruangan.