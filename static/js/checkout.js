/* Checkout: friendly inline validation before the form is sent. The server still validates everything. */
(function () {
  'use strict';
  const form = document.querySelector('[data-checkout-form]');
  if (!form) return;
  const rules = {
    full_name: (v) => (v.trim().length >= 2 ? '' : 'Enter your full name.'),
    phone: (v) => (/^\+?[0-9 ]{8,15}$/.test(v.trim()) ? '' : 'Enter a valid phone number, digits only.'),
    email: (v) => (/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v.trim()) ? '' : 'Enter a valid email address.'),
    line1: (v) => (v.trim() ? '' : 'Enter the street address.'),
    city: (v) => (v.trim() ? '' : 'Enter your city.'),
    state: (v) => (v.trim() ? '' : 'Enter your state.'),
    pincode: (v) => (/^[1-9][0-9]{5}$/.test(v.trim()) ? '' : 'Enter the 6-digit PIN code.'),
  };
  const show = (input, msg) => {
    const box = input.closest('.field'); if (!box) return;
    let el = box.querySelector('.field-error[data-js]');
    input.classList.toggle('is-invalid', !!msg); input.setAttribute('aria-invalid', msg ? 'true' : 'false');
    if (msg) {
      if (!el) { el = document.createElement('div'); el.className = 'error field-error'; el.dataset.js = '1'; el.id = input.id + '-err'; box.appendChild(el); input.setAttribute('aria-describedby', el.id); }
      el.textContent = msg;
    } else if (el) el.remove();
  };
  const check = (name) => { const input = form.elements[name]; if (!input) return ''; const msg = rules[name](input.value); show(input, msg); return msg; };
  Object.keys(rules).forEach((n) => { const i = form.elements[n]; if (i) i.addEventListener('blur', () => { if (i.value) check(n); }); });
  form.addEventListener('submit', (e) => {
    const bad = Object.keys(rules).filter((n) => check(n));
    if (bad.length) {
      e.preventDefault(); const first = form.elements[bad[0]]; first.focus();
      let top = document.querySelector('[data-js-summary]');
      if (!top) { top = document.createElement('p'); top.className = 'form-error'; top.setAttribute('role', 'alert'); top.dataset.jsSummary = '1'; form.insertBefore(top, form.firstChild.nextSibling); }
      top.textContent = 'Please fix the highlighted fields below.';
    }
  });
})();
