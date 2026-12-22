/* Cart: plus/minus quantity buttons. The form still works as a plain "Update" button without JS. */
(function () {
  'use strict';
  document.querySelectorAll('[data-cart-qty]').forEach((form) => {
    const input = form.querySelector('input[name=quantity]');
    const update = form.querySelector('.qty__update');
    form.classList.add('has-js');
    form.querySelectorAll('[data-step]').forEach((b) => b.addEventListener('click', () => {
      const max = parseInt(input.max || '99', 10);
      input.value = Math.max(0, Math.min(max, (parseInt(input.value, 10) || 0) + parseInt(b.dataset.step, 10)));
      clearTimeout(form._t); form._t = setTimeout(() => form.requestSubmit ? form.requestSubmit() : form.submit(), 650);
    }));
    input.addEventListener('change', () => { clearTimeout(form._t); form.requestSubmit ? form.requestSubmit() : form.submit(); });
    if (update) update.hidden = true;
  });
})();
