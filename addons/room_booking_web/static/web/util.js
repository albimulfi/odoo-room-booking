(function () {
  'use strict';

  const RB = window.RB = window.RB || {};
  const DAYS = ['Minggu', 'Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu'];
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'];

  function pad(number) { return String(number).padStart(2, '0'); }

  function toDateString(date) {
    return date.getFullYear() + '-' + pad(date.getMonth() + 1) + '-' + pad(date.getDate());
  }

  // 'YYYY-MM-DD' hari ini (menurut jam browser)
  RB.today = function () { return toDateString(new Date()); };

  RB.addDays = function (dateString, days) {
    const parts = dateString.split('-').map(Number);
    return toDateString(new Date(parts[0], parts[1] - 1, parts[2] + days));
  };

    // Senin dari minggu yang memuat tanggal itu: '2026-11-26' (Kamis) -> '2026-11-23'
  RB.weekStart = function (dateString) {
    const parts = dateString.split('-').map(Number);
    const date = new Date(parts[0], parts[1] - 1, parts[2]);
    return RB.addDays(dateString, -((date.getDay() + 6) % 7));
  };

  // 'YYYY-MM-DD' -> 'Kamis, 26 Nov 2026'
  RB.dateLabel = function (dateString) {
    const parts = dateString.split('-').map(Number);
    const date = new Date(parts[0], parts[1] - 1, parts[2]);
    return DAYS[date.getDay()] + ', ' + parts[2] + ' ' + MONTHS[parts[1] - 1] + ' ' + parts[0];
  };

  // Waktu dari API sudah berada di zona waktu pengguna ('2026-11-26T09:00+07:00'),
  // jadi tanggal dan jam cukup diambil dari teksnya, tanpa konversi zona waktu di browser.
  RB.isoDate = function (iso) { return iso ? iso.slice(0, 10) : ''; };
  RB.isoTime = function (iso) { return iso ? iso.slice(11, 16) : ''; };

  // 'a=1&b=2' -> { a: '1', b: '2' }
  RB.parseQuery = function (text) {
    return Object.fromEntries(new URLSearchParams(text || '').entries());
  };

  // buildHash('#/rooms', { date: '2026-11-26', n: '' }) -> '#/rooms?date=2026-11-26'
  RB.buildHash = function (base, values) {
    const query = new URLSearchParams();
    Object.entries(values || {}).forEach(function (entry) {
      if (entry[1] !== undefined && entry[1] !== null && entry[1] !== '') {
        query.append(entry[0], entry[1]);
      }
    });
    const text = query.toString();
    return base + (text ? '?' + text : '');
  };

  // Pilihan formulir (tipe ruangan, fasilitas, dst.) cukup diambil sekali.
  let metaPromise = null;
  RB.getMeta = function () {
    if (!metaPromise) {
      metaPromise = RB.api.get('/meta').catch(function (error) {
        metaPromise = null;
        throw error;
      });
    }
    return metaPromise;
  };
})();