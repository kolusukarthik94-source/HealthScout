/* A single owner for card entrances; CSS remains the no-library fallback. */
(() => {
    'use strict';
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    const active = new Set();
    function finish(el) {
        el.style.removeProperty('opacity');
        el.style.removeProperty('transform');
        el.style.removeProperty('transition');
        el.classList.add('hs-revealed');
        active.delete(el);
    }
    window.HSMotion = {
        reveal(el, index = 0) {
            el.classList.add('hs-revealed');
            if (reduced.matches || !window.gsap) return;
            active.add(el);
            el.style.transition = 'none';
            window.gsap.fromTo(el, {opacity: 0.4, y: 8}, {
                opacity: 1, y: 0, duration: 0.32,
                delay: Math.min(index, 5) * 0.035,
                ease: 'power1.out', overwrite: 'auto',
                onComplete: () => finish(el)
            });
        }
    };
    reduced.addEventListener('change', () => {
        if (!reduced.matches) return;
        for (const el of active) {
            window.gsap?.killTweensOf(el);
            finish(el);
        }
    });
})();
