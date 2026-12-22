(function () {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const csrf = () => (document.querySelector('meta[name="csrf-token"]') || {}).content || '';
  const systemReduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  let reduced = systemReduced.matches || document.documentElement.dataset.motionReduced === 'true';
  const motionToggle = $('[data-motion-toggle]');
  if (motionToggle) {
    const syncMotionToggle = () => {
      const optedOut = document.documentElement.dataset.motionReduced === 'true';
      motionToggle.setAttribute('aria-pressed', String(optedOut || systemReduced.matches));
      motionToggle.textContent = optedOut || systemReduced.matches ? 'Motion effects are reduced' : 'Turn off motion effects';
      motionToggle.disabled = systemReduced.matches;
      motionToggle.title = systemReduced.matches ? 'Your device prefers reduced motion' : '';
    };
    syncMotionToggle();
    motionToggle.addEventListener('click', () => {
      if (systemReduced.matches) return;
      const optingOut = document.documentElement.dataset.motionReduced !== 'true';
      if (optingOut) document.documentElement.dataset.motionReduced = 'true';
      else delete document.documentElement.dataset.motionReduced;
      try { localStorage.setItem('rajputi-motion', optingOut ? 'reduce' : 'full'); } catch (_) {}
      reduced = systemReduced.matches || optingOut;
      if (reduced) {
        document.querySelectorAll('[data-reveal]:not(.is-in)').forEach((el) => el.classList.add('is-in'));
        if (header) header.classList.remove('is-hidden');
        document.querySelectorAll('.fly-dot').forEach((el) => el.remove());
      }
      syncMotionToggle();
      window.dispatchEvent(new CustomEvent('rajputi:motionchange', { detail: { reduced } }));
    });
    systemReduced.addEventListener?.('change', () => {
      reduced = systemReduced.matches || document.documentElement.dataset.motionReduced === 'true';
      syncMotionToggle();
      window.dispatchEvent(new CustomEvent('rajputi:motionchange', { detail: { reduced } }));
    });
  }

  const header = $('.site-header');
  const nav = $('#site-nav');
  const menuBtn = $('[data-menu-btn]');
  const searchBtn = $('[data-search-btn]');
  const searchBar = $('[data-search-bar]');
  const menuOpen = () => !!(nav && nav.classList.contains('is-open'));
  const searchOpen = () => !!(searchBar && searchBar.classList.contains('is-open'));

  // ---- Header: solid after first scroll, hides on scroll down and returns on scroll up; page progress line ----
  const progress = document.createElement('div');
  progress.className = 'page-progress'; progress.setAttribute('aria-hidden', 'true');
  if (!document.body.hasAttribute('data-hero')) document.body.appendChild(progress);
  let lastY = window.scrollY, ticking = false;
  const onScroll = () => {
    ticking = false;
    const y = window.scrollY, dy = y - lastY;
    if (header) {
      header.classList.toggle('is-solid', y > 40 || menuOpen());
      if (Math.abs(dy) > 6) {
        const lock = menuOpen() || searchOpen();
        if (!reduced && dy > 0 && y > 160 && !lock) header.classList.add('is-hidden');
        else if (dy < 0 || y <= 160 || lock) header.classList.remove('is-hidden');
        lastY = y;
      }
    }
    if (progress.isConnected) {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      progress.style.transform = `scaleX(${max > 0 ? Math.min(y / max, 1).toFixed(4) : 0})`;
    }
  };
  window.addEventListener('scroll', () => { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, { passive: true });
  if (header) header.addEventListener('focusin', () => header.classList.remove('is-hidden'));
  onScroll();

  // ---- Menu (staggered links, page scroll locked while open) and search ----
  if (nav) $$('a', nav).forEach((a, i) => a.style.setProperty('--n', i));
  const setMenu = (open) => {
    if (!nav || !menuBtn) return;
    nav.classList.toggle('is-open', open);
    menuBtn.setAttribute('aria-expanded', String(open));
    menuBtn.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    document.body.classList.toggle('menu-open', open);
    if (header) { header.classList.remove('is-hidden'); header.classList.toggle('is-solid', open || window.scrollY > 40); }
  };
  if (menuBtn) menuBtn.addEventListener('click', () => setMenu(!menuOpen()));
  if (nav) nav.addEventListener('click', (e) => { if (e.target.closest('a')) setMenu(false); });
  window.addEventListener('resize', () => { if (window.innerWidth > 960 && menuOpen()) setMenu(false); });
  if (window.innerWidth <= 960) $$('.filter-panel').forEach((panel) => { panel.open = false; });
  if (searchBtn && searchBar) searchBtn.addEventListener('click', () => {
    const open = searchBar.classList.toggle('is-open');
    searchBtn.setAttribute('aria-expanded', String(open));
    if (open) { $('input', searchBar).focus(); if (header) { header.classList.add('is-solid'); header.classList.remove('is-hidden'); } }
  });
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (menuOpen()) setMenu(false);
    if (searchOpen()) { searchBar.classList.remove('is-open'); searchBtn.setAttribute('aria-expanded', 'false'); }
  });

  // ---- Toast and cart badge ----
  const toastEl = $('[data-toast]');
  let toastTimer;
  const toast = (msg) => {
    if (!toastEl) return;
    toastEl.textContent = msg; toastEl.classList.add('is-on');
    clearTimeout(toastTimer); toastTimer = setTimeout(() => toastEl.classList.remove('is-on'), 3200);
  };
  const cartLink = () => $('a.tool[href$="/cart/"]');
  const setCount = (n) => {
    const link = cartLink(); if (!link) return;
    let badge = $('.count', link);
    if (!badge && n) { badge = document.createElement('span'); badge.className = 'count'; link.appendChild(badge); }
    if (badge) { badge.textContent = n; badge.hidden = !n; }
  };
  const flyToCart = (from) => {
    const cart = cartLink();
    if (!cart || !from || reduced || !from.animate) return;
    if (header) header.classList.remove('is-hidden');
    const a = from.getBoundingClientRect(), b = cart.getBoundingClientRect();
    const sx = a.left + a.width / 2, sy = a.top + a.height / 2;
    const dot = document.createElement('i'); dot.className = 'fly-dot';
    dot.style.left = `${sx - 9}px`; dot.style.top = `${sy - 9}px`;
    document.body.appendChild(dot);
    const dx = b.left + b.width / 2 - sx, dy = b.top + b.height / 2 - sy;
    const anim = dot.animate([
      { transform: 'translate(0,0) scale(1)', opacity: 1 },
      { transform: `translate(${dx * 0.5}px, ${dy * 0.5 - 70}px) scale(1.25)`, opacity: 1, offset: 0.5 },
      { transform: `translate(${dx}px, ${dy}px) scale(.3)`, opacity: 0.3 },
    ], { duration: 760, easing: 'cubic-bezier(.22,.61,.36,1)' });
    anim.onfinish = () => { dot.remove(); cart.classList.remove('bump'); void cart.offsetWidth; cart.classList.add('bump'); };
  };

  // ---- Add to cart without leaving the page ----
  document.addEventListener('submit', async (event) => {
    const form = event.target.closest('[data-ajax-cart]');
    if (!form) return;
    if (event.submitter && event.submitter.name === 'buy_now') return; // "Buy now" goes straight to checkout
    event.preventDefault();
    const button = event.submitter || $('button[type=submit]', form);
    const animated = button && button.hasAttribute('data-add-btn'); // product page button: tick animation, label stays
    const label = button ? button.textContent : '';
    if (button) { button.disabled = true; button.classList.add('is-busy'); }
    try {
      const response = await fetch(form.action, { method: 'POST', body: new FormData(form), headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrf() }, credentials: 'same-origin' });
      const data = await response.json();
      toast(data.message || (data.ok ? 'Added to cart.' : 'Could not add to cart.'));
      if (data.ok) {
        setCount(data.count); flyToCart(button);
        if (animated) button.classList.add('is-added'); else if (button) button.textContent = 'Added';
      } else {
        const err = $('[data-form-error]', form);
        if (err) { err.textContent = data.message || 'Could not add to cart.'; err.hidden = false; }
      }
    } catch (_) { toast('Network problem. Please try again.'); }
    setTimeout(() => { if (button) { button.disabled = false; button.classList.remove('is-busy', 'is-added'); if (!animated) button.textContent = label; } }, 1600);
  });

  // ---- Wishlist ----
  document.addEventListener('click', async (event) => {
    const button = event.target.closest('[data-wish]');
    if (!button) return;
    event.preventDefault();
    const body = new FormData(); body.append('product_id', button.dataset.productId);
    try {
      const response = await fetch(button.dataset.url, { method: 'POST', body, headers: { 'X-Requested-With': 'XMLHttpRequest', 'X-CSRFToken': csrf() }, credentials: 'same-origin' });
      if (response.status === 401) { window.location.href = '/account/login/?next=' + encodeURIComponent(window.location.pathname); return; }
      const data = await response.json();
      $$('[data-wish][data-product-id="' + button.dataset.productId + '"]').forEach((b) => {
        b.classList.toggle('is-on', data.wished); b.setAttribute('aria-pressed', String(data.wished));
        b.classList.remove('pop'); void b.offsetWidth; if (data.wished) b.classList.add('pop');
      });
      toast(data.wished ? 'Added to your wishlist.' : 'Removed from your wishlist.');
    } catch (_) { toast('Network problem. Please try again.'); }
  });

  // ---- Quick view (centered on laptops, bottom sheet on phones) ----
  const modal = $('[data-modal]'), modalBody = $('[data-modal-body]');
  const closeModal = () => { modal.classList.remove('is-open'); document.body.style.overflow = ''; setTimeout(() => { if (!modal.classList.contains('is-open')) modalBody.innerHTML = ''; }, 350); };
  document.addEventListener('click', async (event) => {
    const trigger = event.target.closest('[data-quick]');
    if (trigger && modal) {
      event.preventDefault();
      try {
        const response = await fetch(trigger.dataset.url, { headers: { 'X-Requested-With': 'XMLHttpRequest' }, credentials: 'same-origin' });
        if (!response.ok) throw new Error('bad');
        modalBody.innerHTML = await response.text();
        modal.classList.add('is-open'); document.body.style.overflow = 'hidden';
        const close = $('[data-modal-close]', modal); if (close) close.focus();
      } catch (_) { toast('Could not open quick view.'); }
      return;
    }
    if (modal && (event.target.closest('[data-modal-close]') || event.target === modal)) closeModal();
  });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && modal && modal.classList.contains('is-open')) closeModal(); });

  // ---- Scroll reveals: staggered, one-time, transform/opacity only ----
  if (!reduced && 'IntersectionObserver' in window) {
    const groups = [
      ['.sec-head', 'up'], ['.page-head', 'up'], ['.card', 'up'], ['.medal', 'scale'], ['.goldband', 'fade'],
      ['.split > *', 'up'], ['.panel', 'up'], ['.pd > *', 'up'], ['.join a', 'up'], ['.footer-grid > *', 'up'], ['.assure', 'fade'], ['.auth', 'up'],
    ];
    const io = new IntersectionObserver((entries) => entries.forEach((entry) => {
      if (entry.isIntersecting) { entry.target.classList.add('is-in'); io.unobserve(entry.target); }
    }), { threshold: 0.12, rootMargin: '0px 0px -6% 0px' });
    groups.forEach(([selector, kind], g) => {
      const items = $$(selector).filter((el) => !el.closest('.stage, .modal, .site-header, .stage__chapters') && !el.hasAttribute('data-reveal'));
      const parents = new Map();
      items.forEach((el) => {
        const idx = parents.get(el.parentElement) || 0; parents.set(el.parentElement, idx + 1);
        el.setAttribute('data-reveal', kind === 'up' ? '' : kind);
        el.style.setProperty('--i', Math.min(idx, 6));
        io.observe(el);
      });
    });
    // safety net: never leave content hidden if something goes wrong
    setTimeout(() => $$('[data-reveal]:not(.is-in)').forEach((el) => { const r = el.getBoundingClientRect(); if (r.top < window.innerHeight && r.bottom > 0) el.classList.add('is-in'); }), 2500);
  }

  // ---- Images fade in as they arrive (below-the-fold images only) ----
  if (!reduced) {
    $$('main img[loading="lazy"]').forEach((img) => {
      if (img.complete && img.naturalWidth) return;
      img.classList.add('img-wait');
      const done = () => { img.classList.remove('img-wait'); img.classList.add('img-in'); };
      img.addEventListener('load', done, { once: true });
      img.addEventListener('error', () => img.classList.remove('img-wait'), { once: true });
      setTimeout(() => img.classList.remove('img-wait'), 6000);
    });
  }
})();
