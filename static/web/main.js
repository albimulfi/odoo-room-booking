(function () {
  'use strict';

  const RB = window.RB;

  async function boot() {
    try {
      RB.state.user = await RB.api.get('/me');   // sesi masih berlaku?
    } catch (error) {
      RB.state.user = null;                        // belum login (401) atau server tak terjangkau
    }
    window.addEventListener('hashchange', RB.route);
    if (!location.hash) {
      location.hash = RB.state.user ? '#/' : '#/login';
    } else {
      RB.route();
    }
  }

  window.addEventListener('offline', function () { RB.toast('Koneksi terputus.', 'error'); });
  window.addEventListener('online', function () { RB.toast('Koneksi pulih.', 'ok'); });

  boot();
})();