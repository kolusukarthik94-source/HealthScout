/* ==========================================================================
   HEALTHSCOUT MOTION & TRANSITIONS RUNTIME
   Minimal, vanilla JS orchestrating card effects, IntersectionObserver
   staggered scroll reveals, smooth numeric bed counters, and dialogs.
   ========================================================================== */
(() => {
    'use strict';

    const preference = window.matchMedia('(prefers-reduced-motion: reduce)');

    // 1. Navbar Scroll Border & Position Tracking
    const navbar = document.querySelector('.navbar');
    if (navbar) {
        const updateNavbar = () => {
            if (window.scrollY > 20) {
                navbar.classList.add('is-scrolled');
            } else {
                navbar.classList.remove('is-scrolled');
            }
            document.documentElement.style.setProperty('--navbar-height', `${navbar.getBoundingClientRect().height}px`);
        };
        window.addEventListener('scroll', updateNavbar, { passive: true });
        if ('ResizeObserver' in window) {
            new ResizeObserver(updateNavbar).observe(navbar);
        } else {
            window.addEventListener('resize', updateNavbar, { passive: true });
        }
        updateNavbar();
    }

    // 2. Card transition names; navigation stays with the browser
    const setupViewTransitions = () => {
        // Tag hospital cards with unique view-transition-names
        document.querySelectorAll('.hosp-card, .care-card').forEach((card, idx) => {
            const link = card.querySelector('a[href*="/hospitals/"]');
            const id = link ? link.getAttribute('href').split('/').pop() : idx;
            card.style.viewTransitionName = `hosp-card-${id}`;
        });

        // These are server-rendered pages with page-specific head assets and scripts.
        // Keep normal browser navigation so maps, GPS controls, forms and headers
        // initialize together. Swapping only <main> leaves those controls inactive.

    };

    // 3. Staggered Scroll Reveal (IntersectionObserver fallback)
    let revealObserver;
    const animatedElements = new WeakSet();

    const initScrollReveal = () => {
        if (preference.matches || !('IntersectionObserver' in window)) return;
        revealObserver?.disconnect();

        revealObserver = new IntersectionObserver((entries) => {
            entries.forEach(({ target, isIntersecting }) => {
                if (!isIntersecting || animatedElements.has(target)) return;
                revealObserver.unobserve(target);
                animatedElements.add(target);

                target.animate(
                    [
                        { opacity: 0.15, transform: 'translateY(12px)' },
                        { opacity: 1, transform: 'translateY(0)' }
                    ],
                    {
                        duration: 380,
                        easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
                        fill: 'both'
                    }
                );
            });
        }, { threshold: 0.08 });

        const targets = document.querySelectorAll(
            '.auth-shell, .discovery-hero, .gateway-card, .hosp-card, .home-shortcut, ' +
            '.ops-card, .report-card, .care-card, .emergency-page .triage-card, .access-card'
        );
        targets.forEach((el) => {
            if (!el.hasAttribute('data-hs-reveal')) revealObserver.observe(el);
        });
    };

    // 4. Bed Count Numbers Counter (requestAnimationFrame) - Unknown never animates
    const initBedCounters = () => {
        if (preference.matches) return;
        const countElements = document.querySelectorAll('.bed-count-num, .count-target');
        countElements.forEach((el) => {
            const raw = el.textContent.trim();
            const targetVal = parseInt(raw, 10);
            if (isNaN(targetVal) || raw.toLowerCase().includes('unknown')) return;

            el.textContent = '0';
            const duration = 450;
            const startTime = performance.now();

            const step = (now) => {
                const progress = Math.min((now - startTime) / duration, 1);
                // Ease out quad
                const ease = 1 - (1 - progress) * (1 - progress);
                el.textContent = Math.floor(ease * targetVal);
                if (progress < 1) {
                    requestAnimationFrame(step);
                } else {
                    el.textContent = targetVal;
                }
            };
            requestAnimationFrame(step);
        });
    };

    // 5. Search Inputs Clear Button Toggle
    const initSearchInputs = () => {
        document.querySelectorAll('.site-search-controls, .main-search').forEach((box) => {
            const input = box.querySelector('input');
            const clearBtn = box.querySelector('.search-clear-btn');
            if (!input || !clearBtn) return;

            const toggle = () => {
                if (input.value.trim().length > 0) {
                    clearBtn.classList.add('is-visible');
                } else {
                    clearBtn.classList.remove('is-visible');
                }
            };
            input.addEventListener('input', toggle);
            clearBtn.addEventListener('click', () => {
                input.value = '';
                toggle();
                input.focus();
            });
            toggle();
        });
    };

    // 6. Emergency Button Radius Selector Slide
    const initEmergencyActions = () => {
        document.querySelectorAll('.home-emergency-action, .btn-emergency').forEach((btn) => {
            btn.addEventListener('click', (e) => {
                const slider = document.querySelector('.emergency-radius-selector');
                if (slider) {
                    btn.classList.add('is-loading');
                    slider.classList.add('is-open');
                }
            });
        });
    };

    // Master initialization
    const initInteractive = () => {
        initScrollReveal();
        initBedCounters();
        initSearchInputs();
        initEmergencyActions();
        setupViewTransitions();
    };

    preference.addEventListener('change', () => {
        if (preference.matches) {
            revealObserver?.disconnect();
            document.getAnimations().forEach((a) => a.cancel());
        } else {
            initInteractive();
        }
    });

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initInteractive);
    } else {
        initInteractive();
    }
})();
