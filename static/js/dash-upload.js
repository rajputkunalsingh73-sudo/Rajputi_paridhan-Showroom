// Upload page helper: shrinks phone photos before sending (so 30 photos is a few MB, not 150), shows previews,
// lets you remove a photo, and plays a live 360° preview of the photos you picked.
(function () {
  'use strict';
  const form = document.querySelector('[data-upload-form]');
  if (!form) return;
  const MAX_EDGE = 1600, QUALITY = 0.86, MIN_SPIN = Number(form.dataset.spinMin) || 8, MAX_SPIN = Number(form.dataset.spinMax) || 72;
  const submit = form.querySelector('[data-submit]');
  const overlay = document.querySelector('[data-overlay]');
  const natural = (a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' });
  let busy = 0;
  const setBusy = (d) => { busy += d; if (submit) submit.disabled = busy > 0; };

  async function shrink(file) {
    if (!/^image\/(jpeg|png|webp)$/.test(file.type)) return file;
    try {
      const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' });
      const scale = Math.min(1, MAX_EDGE / Math.max(bitmap.width, bitmap.height));
      if (scale === 1 && file.size < 900 * 1024) { bitmap.close && bitmap.close(); return file; }
      const canvas = document.createElement('canvas');
      canvas.width = Math.round(bitmap.width * scale); canvas.height = Math.round(bitmap.height * scale);
      canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      bitmap.close && bitmap.close();
      const blob = await new Promise((r) => canvas.toBlob(r, 'image/jpeg', QUALITY));
      if (!blob || blob.size >= file.size) return file;
      return new File([blob], file.name.replace(/\.[^.]+$/, '') + '.jpg', { type: 'image/jpeg', lastModified: file.lastModified });
    } catch (_) { return file; }
  }

  const canTransfer = (() => { try { new DataTransfer(); return true; } catch (_) { return false; } })();
  function picker(input, box, { spin = false } = {}) {
    if (!input || !box || !canTransfer || !window.createImageBitmap) return;
    const info = box.parentElement.querySelector('[data-info]');
    const previewRoot = spin ? box.parentElement.querySelector('[data-spin-preview]') : null;
    let files = [], player = null;
    const keyOf = (f) => `${f.name}|${f.size}|${f.lastModified}`;
    const urls = new Map();
    const sync = () => {
      const dt = new DataTransfer(); files.forEach((f) => dt.items.add(f)); input.files = dt.files;
      box.innerHTML = '';
      files.forEach((f, i) => {
        if (!urls.has(keyOf(f))) urls.set(keyOf(f), URL.createObjectURL(f));
        const fig = document.createElement('figure');
        const img = document.createElement('img'); img.src = urls.get(keyOf(f)); img.alt = `Photo ${i + 1}`; img.loading = 'lazy';
        const x = document.createElement('button'); x.type = 'button'; x.textContent = '×'; x.setAttribute('aria-label', `Remove photo ${i + 1}`);
        x.addEventListener('click', () => { URL.revokeObjectURL(urls.get(keyOf(f))); urls.delete(keyOf(f)); files = files.filter((g) => g !== f); sync(); });
        fig.append(img, x); if (!spin && i === 0) { const t = document.createElement('span'); t.textContent = 'Main'; fig.append(t); } box.append(fig);
      });
      if (info) {
        if (!spin) info.textContent = files.length ? `${files.length} photo${files.length === 1 ? '' : 's'} ready` : '';
        else if (!files.length) { info.textContent = ''; info.className = 'info'; }
        else if (files.length < MIN_SPIN) { info.textContent = `${files.length} photos. Add at least ${MIN_SPIN - files.length} more for a 360° view.`; info.className = 'info bad'; }
        else if (files.length > MAX_SPIN) { info.textContent = `${files.length} photos is too many. Remove ${files.length - MAX_SPIN}.`; info.className = 'info bad'; }
        else { info.textContent = `${files.length} photos ready. Check the turn below.`; info.className = 'info ok'; }
      }
      if (spin && previewRoot) {
        if (player) { player.destroy(); player = null; }
        previewRoot.hidden = files.length < MIN_SPIN || files.length > MAX_SPIN;
        if (!previewRoot.hidden && window.RSpin) player = window.RSpin(previewRoot, files.slice().sort(natural).map((f) => urls.get(keyOf(f))), { autoplay: true });
      }
    };
    input.addEventListener('change', async () => {
      const picked = Array.from(input.files);
      setBusy(1);
      if (info) info.textContent = 'Preparing photos…';
      const out = [];
      for (let i = 0; i < picked.length; i++) { out.push(await shrink(picked[i])); if (info) info.textContent = `Preparing photos… ${i + 1} of ${picked.length}`; }
      const have = new Set(files.map(keyOf));
      out.forEach((f) => { if (!have.has(keyOf(f))) files.push(f); });
      if (spin) files.sort(natural);
      sync(); setBusy(-1);
    });
    form.addEventListener('reset', () => { files = []; setTimeout(sync, 0); });
  }
  picker(form.querySelector('#id_new_images'), form.querySelector('[data-previews="photos"]'));
  picker(form.querySelector('#id_spin_photos'), form.querySelector('[data-previews="spin"]'), { spin: true });

  // ---- Three-step flow: one step on screen at a time, checked before moving on ----
  const steps = Array.from(form.querySelectorAll('[data-step]'));
  const tabs = Array.from(document.querySelectorAll('[data-wiz-nav] [data-goto]'));
  const $ = (sel, root = form) => root.querySelector(sel);
  const val = (name) => (form.elements[name] ? form.elements[name].value.trim() : '');
  let current = 1;
  const fieldError = (input, msg) => {
    const box = input.closest('.field'); if (!box) return;
    box.classList.toggle('has-error', !!msg); input.setAttribute('aria-invalid', msg ? 'true' : 'false');
    let el = box.querySelector('.error[data-js]');
    if (msg) { if (!el) { el = document.createElement('div'); el.className = 'error'; el.dataset.js = '1'; box.appendChild(el); } el.textContent = msg; } else if (el) el.remove();
  };
  const stepError = (n, msg) => { const el = $('[data-step-error="' + n + '"]'); if (!el) return; el.textContent = msg || ''; el.hidden = !msg; };
  const validate = (n) => {
    if (n === 1) {
      const photos = form.querySelector('#id_new_images').files.length;
      if (!photos) { stepError(1, 'Add at least one photo so customers can see the piece.'); return false; }
      stepError(1, ''); return true;
    }
    if (n === 2) {
      let first = null;
      const need = (name, msg, test) => { const input = form.elements[name]; if (!input) return; const bad = test ? !test(input.value) : !input.value.trim(); fieldError(input, bad ? msg : ''); if (bad && !first) first = input; };
      need('name', 'Enter the name of the piece.');
      need('category', 'Choose a category.');
      need('price', 'Enter the selling price in rupees.', (v) => Number(v) >= 1);
      if (val('original_price')) need('original_price', 'The original price cannot be lower than the selling price.', (v) => Number(v) >= Number(val('price')));
      else fieldError(form.elements.original_price, '');
      need('stock', 'Enter how many you have (0 if none).', (v) => v !== '' && Number(v) >= 0);
      if (first) { stepError(2, 'Please fix the highlighted fields.'); first.focus(); return false; }
      stepError(2, ''); return true;
    }
    const n3 = form.querySelector('#id_spin_photos').files.length;
    if (n3 && (n3 < MIN_SPIN || n3 > MAX_SPIN)) { const info = form.querySelector('[data-step="3"] [data-info]'); info && info.focus && info.scrollIntoView({ block: 'center' }); return false; }
    return true;
  };
  const review = () => {
    const box = $('[data-review]'); if (!box) return;
    const cat = form.elements.category; const catName = cat && cat.selectedOptions[0] ? cat.selectedOptions[0].textContent : '';
    const photos = form.querySelector('#id_new_images').files.length, spin = form.querySelector('#id_spin_photos').files.length;
    const live = form.elements.is_published && form.elements.is_published.checked;
    const price = Number(val('price')) ? '₹' + Number(val('price')).toLocaleString('en-IN') : '';
    box.innerHTML = '';
    const h = document.createElement('h3'); h.textContent = 'Check before publishing'; box.appendChild(h);
    const dl = document.createElement('dl');
    [['Name', val('name')], ['Category', catName], ['Price', price], ['In stock', val('stock')], ['Photos', String(photos)], ['360° view', spin ? spin + ' photos' : 'None'], ['On the website', live ? 'Visible right away' : 'Hidden until you publish it']].forEach(([k, v]) => { const dt = document.createElement('dt'); dt.textContent = k; const dd = document.createElement('dd'); dd.textContent = v || '-'; dl.append(dt, dd); });
    box.appendChild(dl);
  };
  const go = (n) => {
    current = Math.max(1, Math.min(3, n));
    steps.forEach((el) => { el.hidden = Number(el.dataset.step) !== current; });
    tabs.forEach((b, i) => { b.classList.toggle('is-now', i + 1 === current); b.classList.toggle('is-done', i + 1 < current); if (i + 1 === current) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current'); });
    if (current === 3) review();
    window.scrollTo({ top: 0, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  };
  form.querySelector('#id_new_images').addEventListener('change', () => stepError(1, ''));
  form.classList.add('wiz-on');
  form.querySelectorAll('[data-next]').forEach((b) => b.addEventListener('click', () => { if (validate(current)) go(current + 1); }));
  form.querySelectorAll('[data-back]').forEach((b) => b.addEventListener('click', () => go(current - 1)));
  tabs.forEach((b, i) => b.addEventListener('click', () => { const target = i + 1; for (let n = current; n < target; n++) { if (!validate(n)) { go(n); return; } } go(target); }));
  // if the server sent the form back with errors, open the step that has them
  const firstBad = form.querySelector('.error:not([hidden])');
  go(firstBad ? Number(firstBad.closest('[data-step]').dataset.step) : 1);

  // ---- Publish: send with a progress bar ----
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    for (let n = 1; n <= 3; n++) if (!validate(n)) { go(n); return; }
    const total = (form.querySelector('#id_new_images').files.length || 0) + form.querySelector('#id_spin_photos').files.length;
    if (overlay) { overlay.hidden = false; overlay.querySelector('[data-count]').textContent = String(total); }
    if (submit) submit.disabled = true;
    const bar = overlay && overlay.querySelector('[data-progress]'), txt = overlay && overlay.querySelector('[data-progress-text]');
    const xhr = new XMLHttpRequest();
    xhr.open('POST', form.action || window.location.href);
    xhr.upload.addEventListener('progress', (ev) => { if (ev.lengthComputable && bar) { const pct = Math.round(ev.loaded / ev.total * 100); bar.value = pct; txt.textContent = pct >= 100 ? 'Saving…' : pct + '%'; } });
    xhr.addEventListener('load', () => {
      const final = xhr.responseURL || '';
      if (final && !xhr.responseURL.endsWith('#') && xhr.status === 200 && xhr.getResponseHeader('Content-Type').indexOf('text/html') === 0 && /data-upload-form/.test(xhr.responseText)) {
        // the server found a problem: show its page with the messages beside each field
        document.open(); document.write(xhr.responseText); document.close(); return;
      }
      window.location.assign(final || window.location.href);
    });
    xhr.addEventListener('error', () => { if (overlay) overlay.hidden = true; if (submit) submit.disabled = false; stepError(3, 'The upload did not finish. Check your connection and press Publish again.'); const el = $('[data-step-error="3"]'); if (!el) { const p = document.createElement('p'); p.className = 'error'; p.setAttribute('role', 'alert'); p.textContent = 'The upload did not finish. Check your connection and press Publish again.'; $('[data-step="3"]').appendChild(p); } });
    xhr.send(new FormData(form));
  });
})();
