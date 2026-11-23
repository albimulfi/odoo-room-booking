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

  boot();
})();