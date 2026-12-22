(function () {
  'use strict';
  const root = document.querySelector('[data-spin-current]'), data = document.getElementById('spin-frames');
  if (root && data && window.RSpin) window.RSpin(root, JSON.parse(data.textContent), { autoplay: true });
})();
