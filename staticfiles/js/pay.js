(function () {
  'use strict';
  const root = document.getElementById('pay-root');
  if (!root) return;
  const d = root.dataset;
  const message = document.getElementById('pay-message');
  const form = document.getElementById('verify-form');
  const open = () => {
    if (!window.Razorpay) { message.textContent = 'The payment window could not load. Check your connection and refresh the page.'; return; }
    const rzp = new window.Razorpay({
      key: d.key, amount: d.amount, currency: 'INR', order_id: d.rzOrder, name: d.shop, description: 'Order ' + d.order,
      prefill: { name: d.name, email: d.email, contact: d.phone }, theme: { color: '#5b1224' },
      handler: (r) => {
        form.razorpay_order_id.value = r.razorpay_order_id;
        form.razorpay_payment_id.value = r.razorpay_payment_id;
        form.razorpay_signature.value = r.razorpay_signature;
        form.submit();  // the server verifies the signature before marking the order paid
      },
      modal: { ondismiss: () => { message.textContent = 'Payment was not completed. You can try again.'; } },
    });
    rzp.on('payment.failed', () => { message.textContent = 'That payment did not go through. You can try again with another method.'; });
    rzp.open();
  };
  document.getElementById('pay-btn').addEventListener('click', open);
})();
