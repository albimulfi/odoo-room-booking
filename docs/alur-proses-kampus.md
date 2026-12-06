# Alur proses reservasi ruangan kampus

## Peran
- **Pemohon:** mahasiswa (akun portal, hanya memakai web `/booking`), dosen, atau staf (akun internal); dapat
  mengatasnamakan organisasi atau unit.
- **Pengelola ruangan:** petugas sarana prasarana atau kepala lab yang berwenang menyetujui ruangan tertentu.
- **Admin fasilitas:** mengelola data ruangan, organisasi, jadwal kuliah, dan dapat memproses semua ruangan.
- **Manajemen:** membaca laporan penggunaan ruangan.

## Alur
1. Pemohon mencari ruangan kosong sesuai waktu, jumlah peserta, dan fasilitas.
2. Pemohon membuat booking: kategori keperluan, nama kegiatan, organisasi (jika ada), dan jumlah peserta.
3. Saat diajukan, sistem memeriksa aturan otomatis: bentrok dengan booking yang sudah Disetujui dan dengan jadwal
   kuliah, kapasitas, jam operasional, jeda persiapan, batas pengajuan bulanan, dan riwayat tidak hadir. Pengajuan
   yang masih menunggu tidak mengunci slot, jadi beberapa pemohon boleh mengajukan slot yang sama dan approver
   memilih salah satunya. Slot terkunci saat booking disetujui.
4. Pengelola ruangan menerima tugas, lalu menyetujui atau menolak (dengan alasan). Saat membuka pengajuan, approver
   melihat peringatan bila ada pengajuan lain yang bersaing untuk slot yang sama. Saat satu pengajuan disetujui,
   pengajuan bersaing lainnya otomatis ditolak dengan alasan standar. Pemohon yang disetujui maupun yang ditolak
   menerima email.
5. Hari-H, pemohon check-in (dibuka sekian menit sebelum acara, parameter `room_booking.checkin_early_minutes`,
   bawaan 15). Jika 15 menit setelah mulai tidak check-in, status menjadi Tidak Hadir dan slot dilepas.
6. Peserta check-in dengan memindai QR yang ditampilkan pemohon di layar atau proyektor. QR berganti tiap menit dan
   peserta wajib login; nama dan NIM / NIP tercatat dari akun. Peserta tanpa akun atau tanpa NIM / NIP dicatat
   manual oleh pemohon.
7. Admin Fasilitas dapat mewajibkan peserta berada di sekitar ruangan saat check-in (lintang, bujur, dan radius
   diisi di data ruangan; bawaannya mati). Pemeriksaan ini mencegah check-in dari tempat jauh, tetapi tidak kebal
   pemalsuan lokasi, dan di server produksi butuh HTTPS.
8. Kehadiran peserta dicatat.
9. Seluruh data masuk laporan.

## Aturan
1. **Penanggung jawab ruangan.** Setiap ruangan wajib punya minimal satu pengelola aktif. Ruangan tanpa pengelola
   tidak dapat diajukan; pemohon diminta menghubungi Admin Fasilitas. Yang memproses pengajuan adalah pengelola
   ruangan itu atau Admin Fasilitas. Pemohon tidak boleh memproses booking miliknya sendiri; bila pemohonnya adalah
   pengelola ruangan itu, tugas dikirim ke Admin Fasilitas dan hanya Admin Fasilitas yang boleh memprosesnya.
   Pengecualian (jalur cadangan, bukan alur normal): bila ruangan yang sudah menerima pengajuan kehilangan seluruh
   pengelolanya, pengajuan itu dapat diproses Approver mana pun.
2. **Toleransi mulai.** Booking yang sudah melewati batas toleransi mulai (parameter `room_booking.noshow_grace_minutes`,
   bawaan 15 menit) tidak bisa disetujui lagi, hanya bisa ditolak.
3. **Jeda persiapan.** Antar booking di ruangan yang sama dapat diberi jeda persiapan (parameter
   `room_booking.buffer_minutes`, bawaan 0 menit). Pengajuan yang jaraknya kurang dari jeda dengan booking Disetujui
   ditolak, di sisi sebelum maupun sesudah. Jeda hanya dijaga oleh pemeriksaan aplikasi, sedangkan constraint
   database hanya mencegah bentrok persis.
4. **Batas pengajuan dan tidak hadir.** Setiap pemohon dibatasi sejumlah pengajuan per bulan kegiatan (parameter
   `room_booking.max_monthly_requests`, bawaan 3; Draft, Ditolak, dan Dibatalkan tidak dihitung) dan tidak dapat
   mengajukan bila sudah terlalu sering tidak hadir (parameter `room_booking.max_no_show`, bawaan 3 dalam 30 hari).
5. **Jadwal kuliah.** Jadwal kuliah rutin dimasukkan sekali per semester sebagai blokir mingguan berulang per
   ruangan (menu Konfigurasi > Jadwal Kuliah, dapat diimpor dari CSV). Keputusan tim BA 1 Des 2026: jadwal kuliah
   menutup ruangan pada hari dan jam tersebut, sehingga pengajuan yang bersinggungan ditolak sistem, ruangan yang
   sedang dipakai kuliah tidak muncul di pencarian ruangan kosong, dan jadwal kuliah tidak melalui persetujuan.
   Rinciannya ada di [jadwal-kuliah.md](jadwal-kuliah.md).
6. **Pembatalan.** Pembatalan dan pengembalian ke Draft hanya boleh dilakukan oleh pemohon booking itu, pengelola
   ruangan tersebut, atau Admin Fasilitas. Approver ruangan lain tidak dapat membatalkan booking yang bukan
   wewenangnya.