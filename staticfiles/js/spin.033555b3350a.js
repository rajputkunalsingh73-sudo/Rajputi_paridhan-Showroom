// 360° viewer: draws a set of photos taken around an item; drag, swipe, slider or arrow keys turn it, and it turns by itself until touched.
(function (global) {
  'use strict';
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const SECONDS_PER_TURN = 9;

  function RSpin(root, urls, opts) {
    opts = opts || {};
    const n = urls.length;
    root.classList.add('spin');
    root.innerHTML = '';
    root.tabIndex = 0;
    root.setAttribute('role', 'group');
    root.setAttribute('aria-label', '360 degree view. Drag left or right to turn the item, or use the arrow keys.');
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
    const canvas = el('canvas', 'spin__canvas');
    const hint = el('div', 'spin__hint', 'Drag to turn');
    const status = el('div', 'spin__status', 'Loading 360° view…');
    const bar = el('div', 'spin__bar');
    const play = el('button', 'spin__play'); play.type = 'button';
    const range = el('input', 'spin__range'); range.type = 'range'; range.min = '0'; range.max = String(n - 1); range.value = '0'; range.setAttribute('aria-label', 'Turn the item');
    bar.append(play, range);
    root.append(canvas, el('span', 'spin__badge', '360°'), hint, status, bar);
    const ctx = canvas.getContext('2d');

    const imgs = new Array(n);
    let loaded = 0, failed = 0, pos = 0, vel = 0, dragging = false, lastX = 0, lastT = 0;
    let auto = !reduced && opts.autoplay !== false, ready = false, visible = true, dirty = true, destroyed = false, raf = 0, last = 0;
    const setPlay = () => { play.textContent = auto ? 'Pause' : 'Play'; play.setAttribute('aria-label', auto ? 'Pause the automatic turn' : 'Turn automatically'); };
    setPlay();

    // load the frames (four at a time)
    let nextIndex = 0;
    const loadNext = () => {
      if (destroyed || nextIndex >= n) return;
      const i = nextIndex++;
      const img = new Image(); imgs[i] = img;
      const finish = (ok) => {
        if (ok) loaded++; else failed++;
        if (i === 0 || loaded === 1) dirty = true;
        status.textContent = `Loading 360° view… ${Math.round(((loaded + failed) / n) * 100)}%`;
        if (loaded + failed >= n) {
          status.hidden = true; ready = true; dirty = true;
          if (!loaded && opts.onerror) opts.onerror();
        }
        loadNext();
      };
      img.onload = () => finish(true); img.onerror = () => finish(false);
      img.src = urls[i];
    };
    for (let k = 0; k < 4; k++) loadNext();

    const frameAt = (i) => { const im = imgs[i]; return im && im.complete && im.naturalWidth ? im : null; };
    const draw = () => {
      const i = ((Math.round(pos) % n) + n) % n;
      let img = frameAt(i);
      for (let d = 1; d < n && !img; d++) img = frameAt((i + d) % n) || frameAt((i - d + n) % n);
      if (!img) return;
      const cw = canvas.width, ch = canvas.height;
      ctx.clearRect(0, 0, cw, ch);
      const s = Math.min(cw / img.naturalWidth, ch / img.naturalHeight);
      const w = img.naturalWidth * s, h = img.naturalHeight * s;
      ctx.drawImage(img, (cw - w) / 2, (ch - h) / 2, w, h);
    };
    const pxPerFrame = () => Math.max(6, (root.clientWidth * 1.3) / n);
    const wrap = () => { pos = ((pos % n) + n) % n; };

    const tick = (t) => {
      raf = requestAnimationFrame(tick);
      const dt = Math.min((t - last) / 1000 || 0.016, 0.1); last = t;
      if (destroyed || !visible) return;
      let moved = dirty;
      if (!dragging) {
        if (auto && ready) { pos += (n / SECONDS_PER_TURN) * dt; moved = true; }
        else if (Math.abs(vel) > 0.02) { pos += vel * dt; vel *= Math.pow(0.04, dt); moved = true; }
      }
      if (moved) { wrap(); draw(); range.value = String(Math.round(pos) % n); dirty = false; }
    };
    raf = requestAnimationFrame(tick);

    const stopAuto = () => { if (auto) { auto = false; setPlay(); } };
    canvas.addEventListener('pointerdown', (e) => {
      dragging = true; stopAuto(); vel = 0; lastX = e.clientX; lastT = e.timeStamp;
      try { canvas.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
      root.classList.add('is-dragging'); hint.classList.add('is-gone');
    });
    canvas.addEventListener('pointermove', (e) => {
      if (!dragging) return;
      const dx = e.clientX - lastX, dt = (e.timeStamp - lastT) / 1000 || 0.016;
      pos -= dx / pxPerFrame(); vel = 0.7 * vel + 0.3 * (-dx / pxPerFrame() / dt);
      lastX = e.clientX; lastT = e.timeStamp; dirty = true;
    });
    const release = () => { dragging = false; root.classList.remove('is-dragging'); vel = Math.max(-n * 2, Math.min(n * 2, vel)); };
    canvas.addEventListener('pointerup', release); canvas.addEventListener('pointercancel', release);
    range.addEventListener('input', () => { stopAuto(); vel = 0; pos = Number(range.value); dirty = true; hint.classList.add('is-gone'); });
    play.addEventListener('click', () => { auto = !auto; if (auto) hint.classList.add('is-gone'); setPlay(); });
    root.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowLeft') { stopAuto(); pos -= 1; dirty = true; e.preventDefault(); }
      else if (e.key === 'ArrowRight') { stopAuto(); pos += 1; dirty = true; e.preventDefault(); }
      else if (e.key === ' ' && e.target === root) { auto = !auto; setPlay(); e.preventDefault(); }
    });

    const resize = () => {
      const d = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.max(1, Math.round(canvas.clientWidth * d)); canvas.height = Math.max(1, Math.round(canvas.clientHeight * d));
      dirty = true;
    };
    const ro = new ResizeObserver(resize); ro.observe(canvas); resize();
    const io = new IntersectionObserver((e) => { visible = e.some((x) => x.isIntersecting); if (visible) dirty = true; }); io.observe(root);

    return {
      setAuto(on) { auto = !!on && !reduced; setPlay(); },
      destroy() { destroyed = true; cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); root.innerHTML = ''; root.classList.remove('spin'); },
    };
  }
  global.RSpin = RSpin;
})(window);
