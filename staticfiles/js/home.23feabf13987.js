(function () {
  'use strict';
  if (!window.gsap || !window.ScrollTrigger) return;
  gsap.registerPlugin(ScrollTrigger);

  const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  const archImages = Array.from(document.querySelectorAll('.arch__in img'));
  const pieces = gsap.utils.toArray('.piece');
  const ids = [];
  let motionActive = false;

  const clearEffects = () => {
    ids.splice(0).forEach((id) => ScrollTrigger.getById(id)?.kill());
    gsap.killTweensOf([...archImages, ...pieces]);
    gsap.set(archImages, { yPercent: 0, clearProps: 'transform' });
    archImages.forEach((img) => { img.style.scale = ''; });
    gsap.set(pieces, { y: 0, opacity: 1, scale: 1, clearProps: 'transform,opacity' });
  };

  const buildEffects = () => {
    if (motionActive || motionQuery.matches || document.documentElement.dataset.motionReduced === 'true') return;
    motionActive = true;
    const amount = window.matchMedia('(max-width: 700px)').matches ? 4 : 8;
    archImages.forEach((img, index) => {
      img.style.scale = '1.18';
      const id = `rajputi-arch-${index}`;
      ids.push(id);
      gsap.fromTo(img, { yPercent: -amount }, {
        yPercent: amount,
        ease: 'none',
        scrollTrigger: { id, trigger: img.closest('.arch'), start: 'top bottom', end: 'bottom top', scrub: 0.6 }
      });
    });
    pieces.forEach((el, index) => {
      const id = `rajputi-piece-${index}`;
      ids.push(id);
      gsap.fromTo(el, { y: 18, opacity: 0, scale: 0.94 }, {
        y: 0, opacity: 1, scale: 1, duration: 0.48, delay: index * 0.055,
        ease: 'power3.out',
        scrollTrigger: { id, trigger: el, start: 'top 92%', once: true }
      });
    });
  };

  const setMotion = (reduced) => {
    if (reduced || motionQuery.matches) {
      motionActive = false;
      clearEffects();
    } else buildEffects();
  };

  setMotion(document.documentElement.dataset.motionReduced === 'true' || motionQuery.matches);
  window.addEventListener('rajputi:motionchange', (event) => setMotion(Boolean(event.detail?.reduced)));
  motionQuery.addEventListener?.('change', (event) => setMotion(event.matches || document.documentElement.dataset.motionReduced === 'true'));
})();
