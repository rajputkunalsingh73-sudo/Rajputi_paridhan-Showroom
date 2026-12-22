(function () {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

  // 360° view is shown first when the product has one; the toggle goes back to the photos
  const gallery = $('.gallery.has-spin');
  if (gallery && window.RSpin) {
    const data = document.getElementById('spin-frames'), root = $('[data-spin-root]', gallery);
    const setMode = (mode) => {
      gallery.classList.toggle('mode-photos', mode === 'photos');
      $$('[data-mode]', gallery).forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.mode === mode)));
      if (player) player.setAuto(mode === 'spin');
    };
    let player = null;
    try { player = window.RSpin(root, JSON.parse(data.textContent), { autoplay: true, onerror: () => setMode('photos') }); } catch (_) { setMode('photos'); }
    $$('[data-mode]', gallery).forEach((b) => b.addEventListener('click', () => setMode(b.dataset.mode)));
  } else if (gallery) { gallery.classList.add('mode-photos'); }

  // Gallery: thumbnails and hover zoom
  const main = $('[data-gallery-main]');
  if (main) {
    const img = $('img', main);
    const thumbs = $$('[data-gallery-thumb]');
    let index = 0, swiped = false;
    const show = (i) => {
      if (!thumbs.length) return;
      index = (i + thumbs.length) % thumbs.length;
      const btn = thumbs[index];
      img.classList.add('is-out');
      const swap = () => { img.src = btn.dataset.src; img.alt = btn.dataset.alt || ''; img.onload = () => img.classList.remove('is-out'); setTimeout(() => img.classList.remove('is-out'), 600); };
      setTimeout(swap, 170);
      thumbs.forEach((b) => b.setAttribute('aria-current', String(b === btn)));
    };
    thumbs.forEach((btn, i) => btn.addEventListener('click', () => show(i)));
    // swipe left/right on the main photo (phones)
    let sx = 0, sy = 0;
    main.addEventListener('pointerdown', (e) => { sx = e.clientX; sy = e.clientY; swiped = false; });
    main.addEventListener('pointerup', (e) => {
      const dx = e.clientX - sx, dy = e.clientY - sy;
      if (Math.abs(dx) > 45 && Math.abs(dy) < 70 && thumbs.length > 1) { swiped = true; show(index + (dx < 0 ? 1 : -1)); }
    });
    const fine = window.matchMedia('(hover: hover) and (pointer: fine)').matches;
    if (fine) {
      main.addEventListener('mouseenter', () => main.classList.add('is-zoom'));
      main.addEventListener('mouseleave', () => main.classList.remove('is-zoom'));
      main.addEventListener('mousemove', (e) => {
        const r = main.getBoundingClientRect();
        img.style.transformOrigin = ((e.clientX - r.left) / r.width * 100) + '% ' + ((e.clientY - r.top) / r.height * 100) + '%';
      });
    } else {
      main.addEventListener('click', () => { if (swiped) { swiped = false; return; } main.classList.toggle('is-zoom'); });
    }
  }

  // Mobile buy bar appears only after the main buttons scroll out of view
  const sticky = $('.sticky-buy'), actions = $('.pd__actions');
  if (sticky && actions && 'IntersectionObserver' in window) {
    new IntersectionObserver(([e]) => sticky.classList.toggle('is-on', !e.isIntersecting && e.boundingClientRect.top < 0), { threshold: 0 }).observe(actions);
  } else if (sticky) { sticky.classList.add('is-on'); }

  // Quantity and WhatsApp message follow the chosen options
  const form = $('[data-product-form]');
  if (!form) return;
  const qty = $('input[name=quantity]', form);
  const max = parseInt(qty.max || '1', 10);
  const step = (d) => { qty.value = Math.min(max, Math.max(1, (parseInt(qty.value, 10) || 1) + d)); sync(); };
  $('[data-qty-minus]', form).addEventListener('click', () => step(-1));
  $('[data-qty-plus]', form).addEventListener('click', () => step(1));
  const was = $$('[data-wa]');
  const sync = () => {
    if (!was.length || !was[0].dataset.number) return;
    const wa = was[0];
    const size = ($('input[name=size]:checked', form) || {}).value || '';
    const color = ($('input[name=color]:checked', form) || {}).value || '';
    const lines = ['Hello! I am interested in: ' + wa.dataset.name, 'Price: ' + wa.dataset.price];
    if (size) lines.push('Size: ' + size);
    if (color) lines.push('Colour: ' + color);
    lines.push('Quantity: ' + (qty.value || 1), wa.dataset.url);
    const href = 'https://wa.me/' + wa.dataset.number + '?text=' + encodeURIComponent(lines.join('\n'));
    was.forEach((a) => { a.href = href; });
  };
  form.addEventListener('change', sync);
  qty.addEventListener('input', sync);
  sync();
})();
