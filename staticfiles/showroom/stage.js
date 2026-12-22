// The single scrolling screen: scrolling plays a pre-rendered camera walk through the 3D showroom (180 frames).
// Smoothness: frames are decoded off the main thread into a small sliding window, neighbouring frames are blended,
// and easing is frame-rate independent. "Explore freely" loads the same 3D model on demand into this same screen.
import { progressFromScroll, blendFrames, smoothTo, windowFor, activeChapter, chapterScrollTop, clamp } from 'film-core';

const stage = document.querySelector('[data-stage]');
if (stage) boot(stage);

function boot(stage) {
  const $ = (s) => stage.querySelector(s);
  const film = $('[data-film-canvas]');
  const pin = $('.stage__pin');
  const statusEl = $('[data-stage-status]');
  const loadBar = $('[data-stage-loading]');
  const prog = $('[data-stage-prog]');
  const intro = $('[data-stage-intro]');
  const hint = $('[data-stage-hint]');
  const caps = Array.from(stage.querySelectorAll('[data-cap]'));
  const dots = Array.from(stage.querySelectorAll('[data-dot]'));
  const freeBtn = $('[data-stage-free]');
  const fsBtn = $('[data-stage-fullscreen]');
  const ctx = film.getContext('2d', { alpha: false });
  const systemCalm = window.matchMedia('(prefers-reduced-motion: reduce)').matches || (navigator.connection && navigator.connection.saveData);
  const calm = systemCalm || document.documentElement.dataset.motionReduced === 'true';
  if (calm) {
    stage.classList.add('is-fallback'); if (statusEl) statusEl.textContent = '';
    if (!systemCalm) window.addEventListener('rajputi:motionchange', (event) => { if (!event.detail?.reduced) window.location.reload(); });
    return;
  }

  const portrait = window.matchMedia('(max-aspect-ratio: 1/1)').matches;
  const wideOnPhone = window.matchMedia('(max-width: 700px)').matches;
  const firstUrl = portrait && !wideOnPhone ? stage.dataset.m : stage.dataset.d;
  const dir = firstUrl.slice(0, firstUrl.lastIndexOf('/') + 1);
  const count = Number(stage.dataset.count) || 180;
  const chapters = caps.map((c) => ({ from: Number(c.dataset.from), to: Number(c.dataset.to) }));
  const canBitmap = typeof createImageBitmap === 'function';

  const blobs = new Array(count);          // compressed frames (about 25 MB in total)
  const bitmaps = new Map();               // only the frames near the viewer are kept decoded
  const pending = new Set();
  let fetched = 0, ready = false, top = 0, total = 1, target = 0, cur = 0, drawn = -1, raf = 0, lastT = 0;
  let inView = false, free = false, motionSuppressed = false, three = null, travel = 1, lastIdx = -1, introShown = -1, activeCap = -2;

  stage.classList.add('is-live');

  // ---- measuring (never inside the scroll handler, so scrolling does no layout work) ----
  const measure = () => {
    top = stage.getBoundingClientRect().top + window.scrollY;
    total = Math.max(1, stage.offsetHeight - pin.offsetHeight);
  };
  const resize = () => {
    const d = Math.min(window.devicePixelRatio || 1, 2);   // frames are 720 px tall, so more only slows phones down
    const w = Math.max(1, Math.round(film.clientWidth * d)), h = Math.max(1, Math.round(film.clientHeight * d));
    if (film.width !== w || film.height !== h) { film.width = w; film.height = h; drawn = -1; }
    measure(); kick();
  };

  // ---- decoding window ----
  const decode = (i) => {
    if (!blobs[i] || bitmaps.has(i) || pending.has(i)) return;
    pending.add(i);
    const done = (bmp) => { pending.delete(i); if (bmp) { bitmaps.set(i, bmp); drawn = -1; if (!ready) firstPaint(); kick(); } };
    if (canBitmap) createImageBitmap(blobs[i]).then(done, () => done(null));
    else { const url = URL.createObjectURL(blobs[i]); const im = new Image(); im.onload = () => { URL.revokeObjectURL(url); done(im); }; im.onerror = () => done(null); im.src = url; }
  };
  const ensureWindow = () => {
    const idx = Math.round(target * (count - 1));
    const [lo, hi] = windowFor(idx, travel, count);
    for (let i = lo; i <= hi; i++) decode(i);
    for (const [k, b] of bitmaps) if (k < lo - 3 || k > hi + 3) { if (b.close) b.close(); bitmaps.delete(k); }
  };
  const nearest = (i) => {
    if (bitmaps.has(i)) return bitmaps.get(i);
    for (let d = 1; d < count; d++) { const a = bitmaps.get(i - d), b = bitmaps.get(i + d); if (a || b) return a || b; }
    return null;
  };

  // ---- drawing: mix the two neighbouring frames so slow scrolling glides ----
  const paint = (bmp, alpha) => {
    const w = bmp.width, h = bmp.height, s = Math.max(film.width / w, film.height / h);
    ctx.globalAlpha = alpha;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(bmp, (film.width - w * s) / 2, (film.height - h * s) / 2, w * s, h * s);
  };
  // upright phones: show the whole width of the showroom (every shelf), never cropped
  const phone = window.matchMedia('(max-width: 700px) and (orientation: portrait)');
  // k: 0 = whole width with every shelf, 1 = covering the whole screen
  const paintWide = (bmp, zoom = 1, k = 0, alpha = 1) => {
    const fit = film.width / bmp.width, cover = Math.max(fit, film.height / bmp.height);
    const s = (fit + (cover - fit) * k) * zoom, w = bmp.width * s, h = bmp.height * s;
    ctx.globalAlpha = 1;
    if (alpha === 1) { ctx.fillStyle = '#28050c'; ctx.fillRect(0, 0, film.width, film.height); }
    ctx.globalAlpha = alpha; ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(bmp, (film.width - w) / 2, film.height * (0.36 + 0.14 * k) - h / 2, w, h);
    ctx.globalAlpha = 1;
  };
  const soft = (x) => { const v = clamp(x, 0, 1); return v * v * (3 - 2 * v); };
  const drawPhone = (p) => {
    // grows to full screen as scrolling starts, and opens out again at the end of the walk
    const k = Math.min(soft(p / 0.12), soft((0.98 - p) / 0.1));
    stage.classList.toggle('is-full', k > 0.6);
    const moving = p !== target;                     // blend frames only while moving; rest on one sharp frame
    const { a, b, t } = blendFrames(p, count);
    const A = nearest(moving ? a : Math.round(p * (count - 1)));
    if (!A) return false;
    paintWide(A, 1, k);
    const B = moving && bitmaps.get(b);
    if (B && B !== A && t > 0.03) paintWide(B, 1, k, t);
    return true;
  };
  const draw = (p) => {
    if (opening) return false;                       // the opening zoom owns the canvas
    if (phone.matches) return drawPhone(p);
    if (portrait) {                                  // phones: one sharp frame, never two mixed (that looked blurred)
      const F = nearest(Math.round(p * (count - 1)));
      if (F) paint(F, 1);
      return !!F;
    }
    const { a, b, t } = blendFrames(p, count);
    const A = nearest(a);
    if (!A) return false;
    paint(A, 1);
    if (t > 0.03) { const B = bitmaps.get(b); if (B && B !== A) paint(B, t); }
    ctx.globalAlpha = 1;
    return true;
  };
  const firstPaint = () => { resize(); if (draw(cur)) { ready = true; drawn = cur; stage.classList.add('is-ready'); playOpening(); } };

  // ---- phone opening: close up -> zoom out to all shelves -> gentle zoom in -> settle on the full view ----
  let opening = false;
  const playOpening = () => {
    const first = nearest(0);
    if (!first || !phone.matches || window.scrollY > 10) return;
    opening = true;
    const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
    const keys = [[0, 2.2], [1300, 1], [1900, 1], [2700, 1.25], [3400, 1]];   // [milliseconds, zoom]
    const start = performance.now();
    const step = (now) => {
      const ms = Math.max(0, now - start), i = keys.findIndex((k) => k[0] > ms);
      const frame = nearest(0);
      if (i < 0 || !frame || window.scrollY > 10 || free || motionSuppressed) { opening = false; drawn = -1; kick(); return; }
      const [t0, z0] = keys[i - 1], [t1, z1] = keys[i];
      paintWide(frame, z0 + (z1 - z0) * ease((ms - t0) / (t1 - t0)));
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };

  // ---- interface that follows progress (only touches the DOM when something changes) ----
  const updateUI = (p) => {
    const o = 1 - clamp((p - 0.02) / 0.08, 0, 1), shown = Math.round(o * 100);
    if (intro && shown !== introShown) { introShown = shown; intro.style.opacity = String(o); intro.style.pointerEvents = o < 0.3 ? 'none' : ''; intro.style.transform = `translate3d(0, ${(-p * 60).toFixed(1)}px, 0)`; }
    const idx = activeChapter(p, chapters);
    if (idx !== activeCap) {
      activeCap = idx;
      caps.forEach((c, i) => c.classList.toggle('is-on', i === idx));
      dots.forEach((d, i) => { d.classList.toggle('is-on', i === idx); if (i === idx) d.setAttribute('aria-current', 'true'); else d.removeAttribute('aria-current'); });
    }
    if (prog) prog.style.transform = `scaleX(${p.toFixed(4)})`;
    if (hint) hint.classList.toggle('is-gone', p > 0.02 || free);
  };

  // ---- the loop: runs only while there is something to animate ----
  const tick = (now) => {
    raf = 0;
    if (free || !inView || document.hidden) return;
    const dt = Math.min((now - lastT) / 1000 || 0.016, 0.05); lastT = now;
    cur = smoothTo(cur, target, dt, phone.matches ? 5.5 : 8);   // a longer glide on phones
    if (Math.abs(cur - drawn) > 1e-5 && draw(cur)) { drawn = cur; updateUI(cur); }
    if (cur !== target || drawn !== cur) raf = requestAnimationFrame(tick);
  };
  function kick() { if (!raf && !free && !motionSuppressed) { lastT = performance.now(); raf = requestAnimationFrame(tick); } }
  const onScroll = () => {
    if (motionSuppressed) return;
    const p = progressFromScroll(window.scrollY, top, total);
    if (p !== target) { travel = p > target ? 1 : -1; target = p; }
    const idx = Math.round(target * (count - 1));
    if (idx !== lastIdx) { lastIdx = idx; ensureWindow(); }
    kick();
  };
  window.addEventListener('scroll', onScroll, { passive: true });
  new ResizeObserver(resize).observe(pin);
  new IntersectionObserver((e) => { inView = e.some((x) => x.isIntersecting); if (inView) { measure(); onScroll(); } }, { rootMargin: '300px' }).observe(stage);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) { drawn = -1; kick(); } });
  dots.forEach((d, i) => d.addEventListener('click', () => window.scrollTo({ top: chapterScrollTop(chapters[i], top, total), behavior: 'smooth' })));

  // ---- loading: coarse frames first so scrolling works almost at once, then the gaps (six at a time) ----
  const order = [...new Set([8, 4, 2, 1].flatMap((step) => Array.from({ length: count }, (_, i) => i).filter((i) => i % step === 0)))];
  const coarse = Math.ceil(count / 8);
  const fetchNext = () => {
    const i = order.shift(); if (i === undefined) return;
    fetch(dir + String(i + 1).padStart(3, '0') + '.webp', { credentials: 'same-origin' })
      .then((r) => (r.ok ? r.blob() : Promise.reject()))
      .then((b) => {
        blobs[i] = b; fetched++;
        if (loadBar && !free) { loadBar.hidden = fetched >= count; loadBar.value = fetched / count; }
        if (statusEl && !free) statusEl.textContent = fetched < coarse ? `Loading the showroom… ${Math.round((fetched / coarse) * 100)}%` : '';
        ensureWindow(); fetchNext();
      })
      .catch(fetchNext);
  };
  measure(); resize(); target = progressFromScroll(window.scrollY, top, total); cur = target;
  for (let k = 0; k < 6; k++) fetchNext();

  // ---- Explore freely: the same model, loaded only when asked for ----
  const initThree = async () => {
    const THREE = await import('three');
    const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
    const { OrbitControls } = await import('three/addons/controls/OrbitControls.js');
    const { MeshoptDecoder } = await import('three/addons/libs/meshopt_decoder.module.js');
    const canvas = document.createElement('canvas');
    canvas.className = 'stage__live';
    canvas.setAttribute('aria-label', 'Interactive 3D model of the showroom. Drag to look around, pinch or scroll to zoom.');
    canvas.tabIndex = 0;
    pin.insertBefore(canvas, $('.stage__veil'));
    const mobile = window.matchMedia('(max-width: 700px), (pointer: coarse)').matches;
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: !mobile, powerPreference: 'low-power' });
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, mobile ? 1.35 : 1.75));
    const scene = new THREE.Scene(); scene.background = new THREE.Color(0x24080e);
    const camera = new THREE.PerspectiveCamera(60, 1, 0.05, 80);
    scene.add(new THREE.HemisphereLight(0xfff4df, 0x51483e, 2.1));
    const key = new THREE.DirectionalLight(0xffe5c2, 2.0); key.position.set(-5, 8, 9); scene.add(key);
    const fill = new THREE.DirectionalLight(0xffffff, 0.9); fill.position.set(7, 4, -5); scene.add(fill);
    const controls = new OrbitControls(camera, canvas);
    controls.enableDamping = true; controls.enablePan = false; controls.rotateSpeed = 0.55; controls.zoomSpeed = 0.7;
    controls.minDistance = 0.4; controls.maxDistance = 4.5;
    // Start where the film starts: at the entrance, looking down the aisle (room is ~6 x 3.6 x 10.6 m, entrance at +Z)
    const start = new THREE.Vector3(0, 1.65, 4.75);
    const dir3 = new THREE.Vector3(0, 1.25, -2).sub(start).normalize();
    camera.position.copy(start); controls.target.copy(start).addScaledVector(dir3, 3); controls.update();
    let running = false, loop = 0;
    const size = () => {
      const w = pin.clientWidth, h = pin.clientHeight; if (w < 1 || h < 1) return;
      renderer.setSize(w, h, false); camera.aspect = w / h; camera.fov = w / h < 0.8 ? 72 : 60; camera.updateProjectionMatrix();
    };
    const tickLive = () => { if (!running) return; loop = requestAnimationFrame(tickLive); controls.update(); renderer.render(scene, camera); };
    new ResizeObserver(size).observe(pin); size();
    canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); exitFree(); if (statusEl) statusEl.textContent = 'The 3D view was interrupted.'; });
    await new Promise((resolve, reject) => {
      const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
      loader.load(stage.dataset.modelUrl, (gltf) => { scene.add(gltf.scene); resolve(); }, (ev) => {
        if (ev.total) { const r = Math.min(ev.loaded / ev.total, 1); if (loadBar) { loadBar.hidden = false; loadBar.value = r; } if (statusEl) statusEl.textContent = `Loading the 3D model… ${Math.round(r * 100)}%`; }
      }, reject);
    });
    if (loadBar) loadBar.hidden = true; if (statusEl) statusEl.textContent = '';
    return { start() { if (!running) { running = true; size(); tickLive(); } }, stop() { running = false; cancelAnimationFrame(loop); } };
  };
  async function enterFree() {
    if (free || !ready) return;
    freeBtn.disabled = true; freeBtn.textContent = 'Loading 3D…';
    try { three = three || await initThree(); } catch (_) {
      freeBtn.disabled = false; freeBtn.textContent = 'Explore freely';
      if (statusEl) statusEl.textContent = '3D is not available on this device. Keep scrolling to see the showroom.';
      return;
    }
    free = true; freeBtn.disabled = false; freeBtn.textContent = 'Back to scroll tour'; freeBtn.setAttribute('aria-pressed', 'true');
    stage.classList.add('is-free'); updateUI(cur); three.start();
  }
  function exitFree() {
    if (!free) return;
    free = false; if (three) three.stop();
    stage.classList.remove('is-free'); freeBtn.textContent = 'Explore freely'; freeBtn.setAttribute('aria-pressed', 'false');
    drawn = -1; measure(); onScroll(); cur = target; kick();
  }
  freeBtn?.addEventListener('click', () => (free ? exitFree() : enterFree()));
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && free && !document.fullscreenElement) exitFree(); });
  let fsFree = false;
  fsBtn?.addEventListener('click', async () => {
    try {
      if (!document.fullscreenElement) { await pin.requestFullscreen(); fsFree = !free; if (!free) await enterFree(); } else await document.exitFullscreen();
    } catch (_) { /* fullscreen not available */ }
  });
  document.addEventListener('fullscreenchange', () => {
    const on = document.fullscreenElement === pin;
    if (fsBtn) fsBtn.setAttribute('aria-pressed', String(on));
    if (!on && fsFree && free) { exitFree(); fsFree = false; }
    resize();
  });
  window.addEventListener('rajputi:motionchange', (event) => {
    if (!event.detail?.reduced) { window.location.reload(); return; }
    motionSuppressed = true;
    if (free) exitFree();
    cancelAnimationFrame(raf); raf = 0;
    stage.classList.remove('is-live', 'is-ready', 'is-free');
    stage.classList.add('is-fallback');
    if (statusEl) statusEl.textContent = '';
  });
}
