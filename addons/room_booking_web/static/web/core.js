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

    function errorTitle(error) {
    switch (error && error.status) {
      case 0: return 'Tidak ada koneksi';
      case 403: return 'Tidak punya akses';
      case 404: return 'Tidak ditemukan';
      default: return 'Terjadi kesalahan';
    }
  }

  // Galat satu halaman penuh. Coba lagi hanya ditawarkan bila mengulang memang mungkin menolong.
  RB.handleError = function (error) {
    if (error && error.status === 401) {
      RB.state.user = null;
      RB.toast('Sesi berakhir, silakan masuk kembali.', 'error');
      RB.go('#/login');
      return;
    }
    const message = (error && error.message) || 'Terjadi kesalahan.';
    const canRetry = !error || (error.status !== 403 && error.status !== 404);
    RB.setView('<section class="card"><h1>' + errorTitle(error) + '</h1><p class="error">' +
      RB.esc(message) + '</p><div class="actions">' +
      (canRetry ? '<button class="btn primary" type="button" id="retry">Coba lagi</button>' : '') +
      '<a class="btn" href="#/">Ke beranda</a></div></section>');
    if (canRetry) {
      document.getElementById('retry').addEventListener('click', function () { RB.route(); });
    }
  };

  // Kerangka pemuatan: kartu abu yang berdenyut selama data diambil.
  RB.loading = function (label, rows) {
    let html = '<div class="skeleton" role="status"><span class="sr-only">' + RB.esc(label) + '…</span>';
    for (let index = 0; index < (rows || 2); index += 1) {
      html += '<div class="skeleton-card" aria-hidden="true"><i></i><i></i><i></i></div>';
    }
    return html + '</div>';
  };

  // Daftar kosong: judul, penjelasan singkat, dan satu tindakan lanjut (actionsHtml adalah HTML tepercaya).
  RB.emptyState = function (title, text, actionsHtml) {
    return '<section class="card empty"><h2>' + RB.esc(title) + '</h2><p class="muted">' + RB.esc(text) + '</p>' +
      (actionsHtml ? '<div class="actions">' + actionsHtml + '</div>' : '') + '</section>';
  };

  // Galat pada satu bagian halaman: pesan jelas dan tombol Coba lagi. Sesi berakhir (401) diteruskan.
  RB.showError = function (box, error, retry) {
    if (error && error.status === 401) { throw error; }
    box.innerHTML = '<section class="card"><h2>' + errorTitle(error) + '</h2><p class="error" role="alert">' +
      RB.esc((error && error.message) || 'Terjadi kesalahan.') + '</p>' +
      '<button class="btn" type="button" data-retry>Coba lagi</button></section>';
    box.querySelector('[data-retry]').addEventListener('click', function () {
      Promise.resolve(retry()).catch(RB.handleError);
    });
  };

  window.addEventListener('offline', function () { RB.toast('Koneksi internet terputus.', 'error'); });
  window.addEventListener('online', function () { RB.toast('Koneksi kembali.', 'ok'); });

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