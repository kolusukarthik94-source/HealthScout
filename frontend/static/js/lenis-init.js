/**
 * HealthScout · Lenis Smooth Scroll Integration (Darkroom Engineering)
 * Connects Lenis smooth momentum scrolling with HealthScout UI:
 * - Respects prefers-reduced-motion
 * - Auto-offsets for sticky navbar on in-page anchor jumps
 * - Integrates with Back-to-Top button
 * - Zero external CDNs / 100% offline self-hosted
 */
(function() {
    'use strict';

    // 1. Accessibility: never force smooth scrolling if user prefers reduced motion
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        return;
    }

    // 2. Guard: verify Lenis bundle loaded
    if (typeof globalThis.Lenis === 'undefined' && typeof window.Lenis === 'undefined') {
        return;
    }

    var LenisClass = globalThis.Lenis || window.Lenis;

    // 3. Initialize Lenis instance
    var lenis = new LenisClass({
        duration: 1.15,
        easing: function(t) { return Math.min(1, 1.001 - Math.pow(2, -10 * t)); },
        orientation: 'vertical',
        gestureOrientation: 'vertical',
        smoothWheel: true,
        allowNestedScroll: true,
        wheelMultiplier: 0.95,
        touchMultiplier: 1.5,
        infinite: false
    });

    window.lenis = lenis;

    // 4. RequestAnimationFrame ticker loop
    function raf(time) {
        lenis.raf(time);
        requestAnimationFrame(raf);
    }
    requestAnimationFrame(raf);

    // 5. Smooth anchor jumps with sticky navbar offset
    document.addEventListener('click', function(e) {
        var anchor = e.target.closest('a[href*="#"]');
        if (!anchor) return;

        var href = anchor.getAttribute('href');
        if (!href || href === '#' || href.startsWith('javascript:')) return;

        var hashIndex = href.indexOf('#');
        if (hashIndex === -1) return;
        var path = href.substring(0, hashIndex);
        var hash = href.substring(hashIndex);

        // If link points to another page, allow standard page navigation
        if (path && path !== window.location.pathname && path !== window.location.href) {
            return;
        }

        try {
            var target = document.querySelector(hash);
            if (target) {
                e.preventDefault();
                var navbar = document.querySelector('.navbar');
                var navHeight = navbar ? navbar.offsetHeight : 64;
                lenis.scrollTo(target, {
                    offset: -(navHeight + 16),
                    duration: 1.2
                });
                if (history.pushState) {
                    history.pushState(null, '', hash);
                }
            }
        } catch (err) {
            // Ignore invalid CSS selector
        }
    });

    // 6. Hook Back-to-Top button created by interactions.js
    document.addEventListener('click', function(e) {
        var toTop = e.target.closest('.hs-totop, .hs-to-top');
        if (toTop && window.lenis) {
            e.preventDefault();
            window.lenis.scrollTo(0, { duration: 1.2 });
        }
    });

    // 7. Re-calculate page dimensions on resize / DOM changes
    window.addEventListener('resize', function() {
        if (lenis && typeof lenis.resize === 'function') {
            lenis.resize();
        }
    });
})();
