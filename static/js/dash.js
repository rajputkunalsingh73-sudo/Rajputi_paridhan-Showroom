/* Dashboard shell: slide-in menu on phones, auto-submitting filters (no inline handlers: the site's CSP forbids them). */
(function () {
  'use strict';
  const side = document.querySelector('[data-side]'), scrim = document.querySelector('[data-scrim]');
  const opener = document.querySelector('[data-side-open]');
  const open = () => { side.classList.add('is-open'); scrim.hidden = false; requestAnimationFrame(() => scrim.classList.add('is-on')); document.body.classList.add('lock'); opener && opener.setAttribute('aria-expanded', 'true'); const a = side.querySelector('a'); a && a.focus(); };
  const close = () => { side.classList.remove('is-open'); scrim.classList.remove('is-on'); setTimeout(() => { scrim.hidden = true; }, 300); document.body.classList.remove('lock'); opener && opener.setAttribute('aria-expanded', 'false'); opener && opener.focus(); };
  if (side && scrim) {
    opener && opener.addEventListener('click', open);
    scrim.addEventListener('click', close);
    side.querySelector('[data-side-close]').addEventListener('click', close);
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && side.classList.contains('is-open')) close(); });
  }
  document.addEventListener('submit', (e) => { const m = e.target.getAttribute && e.target.getAttribute('data-confirm'); if (m && !window.confirm(m)) e.preventDefault(); });
  document.querySelectorAll('[data-autosubmit]').forEach((el) => el.addEventListener('change', () => el.form && el.form.submit()));
  document.querySelectorAll('.msg--success').forEach((m) => { m.classList.add('msg--pop'); });
})();
