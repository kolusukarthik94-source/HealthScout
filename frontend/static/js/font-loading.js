/* Monitor local brand fonts without hiding text or delaying app controls. */
(function () {
    'use strict';
    const root = document.documentElement;
    if (typeof window.FontFaceObserver !== 'function') {
        root.dataset.fonts = 'unavailable';
        return;
    }
    root.dataset.fonts = 'loading';
    Promise.all([
        new window.FontFaceObserver('HS DM Sans', {weight: 400}).load(null, 5000),
        new window.FontFaceObserver('HS Manrope', {weight: 800}).load(null, 5000)
    ]).then(function () {
        root.dataset.fonts = 'ready';
    }).catch(function () {
        // Keep font-display:swap and the system fallback working even after timeout.
        root.dataset.fonts = 'timeout';
    });
}());
