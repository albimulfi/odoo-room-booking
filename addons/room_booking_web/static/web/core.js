(function () {
  'use strict';

  const RB = window.RB = window.RB || {};
  const viewEl = document.getElementById('view');
  const topbarEl = document.getElementById('topbar');
  const toastEl = document.getElementById('toast');
  const routes = [];
  let toastTimer = null;

  RB.state = { user: null };

  // Tautan "Lewati ke konten": alamat aplikasi memakai hash (#/...), jadi fokus dipindah lewat skrip.
  const skipEl = document.getElementById('skip-link');
  if (skipEl) {
    skipEl.addEventListener('click', function (event) {
      event.preventDefault();
      (viewEl.querySelector('h1') || viewEl).focus();
    });
  }

  // Semua teks dari server HARUS lewat esc() sebelum masuk ke HTML.
  RB.esc = function (value) {
    const map = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
    return String(value === undefined || value === null ? '' : value)
      .replace(/[&<>"']/g, function (ch) { return map[ch]; });
  };

  RB.toast = function (message, kind) {
    toastEl.setAttribute('role', kind === 'error' ? 'alert' : 'status');
    toastEl.textContent = message;
    toastEl.className = 'toast ' + (kind || '');
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.hidden = true; }, 4000);
  };

  RB.setView = function (html) {
    viewEl.innerHTML = html;
    window.scrollTo(0, 0);
  };

  RB.go = function (hash) {
    if (location.hash === hash) { RB.route(); } else { location.hash = hash; }
  };

  // Daftarkan halaman: pola alamat, fungsi penampil, dan opsi:
  // { public: true } hanya untuk yang belum login (mis. halaman masuk);
  // { open: true } untuk siapa saja, login atau tidak (mis. check-in peserta).
  RB.addRoute = function (pattern, render, options) {
    routes.push({
      pattern: pattern, render: render,
      isPublic: !!(options && options.public), isOpen: !!(options && options.open),
    });
  };

  RB.handleError = function (error) {
    if (error && error.status === 401) {
      RB.state.user = null;
      RB.toast('Sesi berakhir, silakan masuk kembali.', 'error');
      RB.go('#/login');
      return;
    }
    const message = (error && error.message) || 'Terjadi kesalahan.';
    const title = error && error.status === 0 ? 'Tidak ada koneksi' : 'Terjadi kesalahan';
    RB.setView('<section class="card"><h1>' + title + '</h1><p class="error">' +
      RB.esc(message) + '</p><button class="btn" type="button" id="retry">Coba lagi</button></section>');
    document.getElementById('retry').addEventListener('click', function () { RB.route(); });
  };

  function renderTopbar() {
    const user = RB.state.user;
    topbarEl.hidden = !user;
    if (!user) { return; }
    document.getElementById('topbar-name').textContent = user.name;
    const hash = location.hash || '#/';
    topbarEl.querySelectorAll('[data-nav]').forEach(function (link) {
      if (hash.indexOf('#/' + link.dataset.nav) === 0) {
        link.setAttribute('aria-current', 'page');
      } else {
        link.removeAttribute('aria-current');
      }
    });
  }

  // Setelah pindah halaman: judul tab mengikuti judul halaman, dan fokus ke judul
  // supaya pembaca layar dan pengguna keyboard tahu halamannya sudah berganti.
  function focusHeading() {
    const heading = viewEl.querySelector('h1');
    document.title = (heading ? heading.textContent + ' · ' : '') + 'RuangIn';
    if (heading) {
      heading.setAttribute('tabindex', '-1');
      heading.focus({ preventScroll: true });
    }
  }

  RB.route = async function () {
    const hash = location.hash || '#/';
    let found = null;
    for (const route of routes) {
      const match = hash.match(route.pattern);
      if (match) { found = { route: route, match: match }; break; }
    }
    if (!found) {
      renderTopbar();
      RB.setView('<section class="card"><h1>Halaman tidak ditemukan</h1>' +
        '<p><a href="#/">Kembali ke beranda</a></p></section>');
      return;
    }
    if (!found.route.isOpen) {
      if (!found.route.isPublic && !RB.state.user) { RB.go('#/login'); return; }
      if (found.route.isPublic && RB.state.user) { RB.go('#/'); return; }
    }
    renderTopbar();
    try {
      await found.route.render(found.match);
      focusHeading();
    } catch (error) {
      RB.handleError(error);
    }
  };
})();