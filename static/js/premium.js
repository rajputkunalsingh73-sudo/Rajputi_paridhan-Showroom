/* Rajputi Paridhan: premium storefront behaviours. Progressive enhancement only: every page works without this file.
   Covers: hero parallax, mobile filter drawer, sort auto-submit + loading placeholders, size guide sheet,
   full screen photo viewer (zoom + swipe), option validation and "chosen" labels on the product page. */
(function () {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const systemReduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  const reduced = () => systemReduced.matches || document.documentElement.dataset.motionReduced === 'true';

  // ---- Hero parallax: the portrait drifts slowly inside its arch (transform only, paused when off screen) ----
  const hero = $('.hero');
  const heroImg = $('[data-parallax]');
  if (hero && heroImg) {
    let ticking = false, visible = true;
    const apply = () => {
      ticking = false;
      if (reduced() || !visible) return;
      const y = Math.min(Math.max(-hero.getBoundingClientRect().top, 0), hero.offsetHeight); // the welcome section now sits below the showroom
      heroImg.style.transform = 'translate3d(0,' + (y * 0.06).toFixed(1) + 'px,0)';
    };
    window.addEventListener('scroll', () => { if (!ticking) { ticking = true; requestAnimationFrame(apply); } }, { passive: true });
    window.addEventListener('rajputi:motionchange', () => { if (reduced()) heroImg.style.transform = ''; });
    if ('IntersectionObserver' in window) new IntersectionObserver(([e]) => { visible = e.isIntersecting; }, { threshold: [0, 0.35, 1] }).observe(hero);
  }
  // The home page now opens on the pinned showroom, which has its own Shop / WhatsApp buttons: hide the round bubble there.
  const pin = $('.stage__pin');
  if (pin && 'IntersectionObserver' in window) new IntersectionObserver(([e]) => { document.body.classList.toggle('hero-in-view', e.intersectionRatio > 0.6); }, { threshold: [0, 0.6, 1] }).observe(pin);

  // ---- Skip showroom: jump past the pinned 3D section and move focus to the next section ----
  $$('[data-skip-showroom]').forEach((a) => a.addEventListener('click', (e) => {
    const target = $(a.getAttribute('href'));
    if (!target) return;
    e.preventDefault();
    target.scrollIntoView({ behavior: reduced() ? 'auto' : 'smooth', block: 'start' });
    if (!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1');
    target.focus({ preventScroll: true });
  }));

  // ---- Shop: filter drawer (phones and tablets), sort auto-submit, loading placeholders ----
  const filters = $('[data-filters]');
  if (filters) {
    const openBtn = $('[data-filters-open]');
    const backdrop = $('.filters-backdrop');
    const closers = $$('[data-filters-close]');
    const mq = window.matchMedia('(max-width: 960px)');
    let lastFocus = null;
    const open = () => {
      lastFocus = document.activeElement;
      filters.classList.add('is-open'); backdrop.hidden = false; requestAnimationFrame(() => backdrop.classList.add('is-on'));
      document.body.classList.add('filters-open-lock'); openBtn && openBtn.setAttribute('aria-expanded', 'true');
      filters.setAttribute('role', 'dialog'); filters.setAttribute('aria-modal', 'true');
      const first = $('input, select, button', filters); first && first.focus({ preventScroll: true });
    };
    const close = () => {
      filters.classList.remove('is-open'); backdrop.classList.remove('is-on');
      setTimeout(() => { backdrop.hidden = true; }, 350);
      document.body.classList.remove('filters-open-lock'); openBtn && openBtn.setAttribute('aria-expanded', 'false');
      filters.removeAttribute('role'); filters.removeAttribute('aria-modal');
      lastFocus && lastFocus.focus && lastFocus.focus({ preventScroll: true });
    };
    openBtn && openBtn.addEventListener('click', open);
    closers.forEach((b) => b.addEventListener('click', close));
    document.addEventListener('keydown', (e) => {
      if (!filters.classList.contains('is-open')) return;
      if (e.key === 'Escape') close();
      if (e.key === 'Tab') { // keep focus inside the open drawer
        const f = $$('a[href], button, input, select', filters).filter((el) => !el.disabled && el.offsetParent !== null);
        if (!f.length) return;
        const a = f[0], z = f[f.length - 1];
        if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
        else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
      }
    });
    mq.addEventListener && mq.addEventListener('change', () => { if (!mq.matches && filters.classList.contains('is-open')) close(); });
  }
  const form = $('[data-filter-form]');
  const skeletons = $('[data-skeletons]');
  const showLoading = () => {
    const wrap = $('.shop-main'); if (!wrap || !skeletons) return;
    wrap.classList.add('is-loading'); skeletons.hidden = false;
  };
  if (form) form.addEventListener('submit', showLoading);
  $$('[data-autosubmit]').forEach((sel) => sel.addEventListener('change', () => { showLoading(); form.requestSubmit ? form.requestSubmit() : form.submit(); }));
  $$('.chips-active a, .cat-strip a, .pagination a').forEach((a) => a.addEventListener('click', () => { if (!a.hasAttribute('aria-current')) showLoading(); }));
  window.addEventListener('pageshow', (e) => { if (e.persisted) { const w = $('.shop-main'); if (w) w.classList.remove('is-loading'); if (skeletons) skeletons.hidden = true; } });

  // ---- Sheets (size guide) ----
  const openSheet = (name) => {
    const sheet = $('[data-sheet="' + name + '"]'); if (!sheet) return;
    sheet.hidden = false; void sheet.offsetWidth; sheet.classList.add('is-open'); document.body.style.overflow = 'hidden';
    sheet._back = document.activeElement; const c = $('[data-sheet-close]', sheet); c && c.focus();
  };
  const closeSheet = (sheet) => {
    sheet.classList.remove('is-open'); document.body.style.overflow = '';
    setTimeout(() => { sheet.hidden = true; }, 320); sheet._back && sheet._back.focus && sheet._back.focus({ preventScroll: true });
  };
  document.addEventListener('click', (e) => {
    const opener = e.target.closest('[data-sheet-open]'); if (opener) { openSheet(opener.dataset.sheetOpen); return; }
    const x = e.target.closest('[data-sheet-close]'); if (x) closeSheet(x.closest('[data-sheet]'));
    else if (e.target.matches('[data-sheet].is-open')) closeSheet(e.target);
  });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') $$('[data-sheet].is-open').forEach(closeSheet); });

  // ---- Product page: show the chosen size / colour next to its label, validate before adding ----
  const pform = $('[data-product-form]');
  if (pform) {
    const label = (name) => $('[data-chosen="' + name + '"]', pform);
    const refresh = () => ['size', 'color'].forEach((n) => {
      const el = label(n); if (!el) return;
      const on = $('input[name=' + n + ']:checked', pform); el.textContent = on ? '· ' + on.value : '';
      const grp = el.closest('.opt'); grp && grp.classList.remove('has-error');
    });
    pform.addEventListener('change', refresh); refresh();
    pform.addEventListener('submit', (e) => {
      const err = $('[data-form-error]', pform);
      if (e.submitter && e.submitter.name === 'buy_now' && !pform.hasAttribute('data-ajax-cart')) return;
      const missing = ['size', 'color'].filter((n) => $$('input[name=' + n + ']', pform).length && !$('input[name=' + n + ']:checked', pform));
      if (missing.length) {
        e.preventDefault(); e.stopPropagation();
        if (err) { err.textContent = 'Please choose your ' + missing.map((m) => (m === 'color' ? 'colour' : m)).join(' and ') + ' first.'; err.hidden = false; }
        missing.forEach((n) => { const g = $('input[name=' + n + ']', pform).closest('.opt'); g && g.classList.add('has-error'); });
        const first = $('.opt.has-error', pform); first && first.scrollIntoView({ behavior: reduced() ? 'auto' : 'smooth', block: 'center' });
      } else if (err) err.hidden = true;
    }, true);
  }

  // ---- Product page: full screen photo viewer with zoom, pan and swipe ----
  const lb = $('[data-lightbox]');
  const mainBox = $('[data-gallery-main]');
  if (lb && mainBox) {
    const img = $('[data-lb-img]', lb), stage = $('[data-lb-stage]', lb), cap = $('[data-lb-cap]', lb);
    let photos = [], idx = 0, scale = 1, tx = 0, ty = 0, back = null;
    const collect = () => {
      const t = $$('[data-gallery-thumb]');
      photos = t.length ? t.map((b) => ({ src: b.dataset.src, alt: b.dataset.alt })) : (($('img', mainBox)) ? [{ src: $('img', mainBox).currentSrc || $('img', mainBox).src, alt: $('img', mainBox).alt }] : []);
    };
    const paint = () => { img.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + scale + ')'; stage.classList.toggle('is-zoomed', scale > 1); };
    const reset = () => { scale = 1; tx = 0; ty = 0; paint(); };
    const show = (i) => { if (!photos.length) return; idx = (i + photos.length) % photos.length; img.src = photos[idx].src; img.alt = photos[idx].alt || ''; reset(); cap.textContent = photos.length > 1 ? 'Photo ' + (idx + 1) + ' of ' + photos.length + '. Double tap to zoom, swipe for the next photo.' : 'Double tap to zoom.'; };
    const open = (startAt) => { collect(); if (!photos.length) return; back = document.activeElement; lb.hidden = false; void lb.offsetWidth; lb.classList.add('is-open'); document.body.classList.add('lb-lock'); show(startAt); $('[data-lb-close]', lb).focus(); };
    const close = () => { lb.classList.remove('is-open'); document.body.classList.remove('lb-lock'); setTimeout(() => { lb.hidden = true; }, 320); back && back.focus && back.focus({ preventScroll: true }); };
    const current = () => { const t = $$('[data-gallery-thumb]'); const i = t.findIndex((b) => b.getAttribute('aria-current') === 'true'); return Math.max(0, i); };
    mainBox.addEventListener('click', (e) => { if (mainBox._swiped) { mainBox._swiped = false; return; } open(current()); });
    mainBox.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(current()); } });
    $('[data-lb-close]', lb).addEventListener('click', close);
    $('[data-lb-prev]', lb).addEventListener('click', () => show(idx - 1));
    $('[data-lb-next]', lb).addEventListener('click', () => show(idx + 1));
    document.addEventListener('keydown', (e) => {
      if (!lb.classList.contains('is-open')) return;
      if (e.key === 'Escape') close(); else if (e.key === 'ArrowRight') show(idx + 1); else if (e.key === 'ArrowLeft') show(idx - 1);
      else if (e.key === 'Tab') { const f = $$('button', lb); const a = f[0], z = f[f.length - 1]; if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); } }
    });
    // zoom: wheel, double click / double tap, pinch; pan when zoomed; swipe when not
    const zoomTo = (s, cx, cy) => {
      const r = img.getBoundingClientRect(); const ns = Math.min(4, Math.max(1, s));
      const px = (cx - (r.left - tx)) / scale, py = (cy - (r.top - ty)) / scale; // point in image coordinates
      tx = cx - (r.left - tx) - px * ns; ty = cy - (r.top - ty) - py * ns; scale = ns;
      if (scale === 1) { tx = 0; ty = 0; } paint();
    };
    stage.addEventListener('wheel', (e) => { e.preventDefault(); zoomTo(scale * (e.deltaY < 0 ? 1.2 : 1 / 1.2), e.clientX, e.clientY); }, { passive: false });
    stage.addEventListener('dblclick', (e) => zoomTo(scale > 1 ? 1 : 2.4, e.clientX, e.clientY));
    const pts = new Map(); let start = null, pinch = 0, lastTap = 0;
    stage.addEventListener('pointerdown', (e) => {
      stage.setPointerCapture(e.pointerId); pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      start = { x: e.clientX, y: e.clientY, tx, ty, t: Date.now() };
      if (pts.size === 2) { const [a, b] = [...pts.values()]; pinch = Math.hypot(a.x - b.x, a.y - b.y); }
      if (e.pointerType === 'touch' && pts.size === 1) { const now = Date.now(); if (now - lastTap < 300) zoomTo(scale > 1 ? 1 : 2.4, e.clientX, e.clientY); lastTap = now; }
    });
    stage.addEventListener('pointermove', (e) => {
      if (!pts.has(e.pointerId)) return; pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pts.size === 2) { const [a, b] = [...pts.values()]; const d = Math.hypot(a.x - b.x, a.y - b.y); if (pinch) zoomTo(scale * d / pinch, (a.x + b.x) / 2, (a.y + b.y) / 2); pinch = d; }
      else if (scale > 1 && start) { tx = start.tx + e.clientX - start.x; ty = start.ty + e.clientY - start.y; paint(); }
    });
    const end = (e) => {
      if (start && pts.size === 1 && scale === 1) { const dx = e.clientX - start.x, dy = e.clientY - start.y; if (Math.abs(dx) > 50 && Math.abs(dy) < 80) show(idx + (dx < 0 ? 1 : -1)); }
      pts.delete(e.pointerId); if (pts.size < 2) pinch = 0; if (!pts.size) start = null;
    };
    stage.addEventListener('pointerup', end); stage.addEventListener('pointercancel', end);
    // swipe on the page's main photo should not also open the viewer
    mainBox.addEventListener('pointerdown', (e) => { mainBox._sx = e.clientX; });
    mainBox.addEventListener('pointerup', (e) => { if (Math.abs(e.clientX - (mainBox._sx || e.clientX)) > 45) mainBox._swiped = true; });
  }
})();
