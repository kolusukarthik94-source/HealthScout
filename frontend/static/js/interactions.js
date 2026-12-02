/* ==========================================================================
   HealthScout · Interaction Runtime
   --------------------------------------------------------------------------
   Progressive enhancement for the HealthScout Jinja frontend.
   Zero dependencies. Zero markup changes required — every behaviour below
   auto-discovers existing elements by their current class names.

   WHAT IT DOES
     1.  Boot flag (.hs-js) so CSS can hide reveal targets without FOUC
     2.  Scroll progress bar
     3.  Back-to-top button with a live progress ring
     4.  Navbar auto-hide on scroll down, reveal on scroll up
     5.  Staggered scroll reveal (IntersectionObserver)
     6.  Pointer spotlight — cards track the cursor
     7.  Click ripple + subtle magnetic pull on buttons
     8.  Number morph — bed counters animate 5 → 4 with a delta badge
     9.  Status flash — pills pulse when a value changes
     10. Re-init after View Transitions / live-update DOM swaps

   PUBLIC API
     window.HSInteractions.init()      re-scan and enhance (idempotent)
     window.HSInteractions.flash(el)   pulse an element once
     window.HSInteractions.morphTo(el, n)  animate a number to n

   RULES
     • Every visual effect is skipped when prefers-reduced-motion is set.
     • Everything is idempotent — safe to call repeatedly.
     • Nothing is written to localStorage and nothing is sent anywhere.
   ========================================================================== */
(() => {
    'use strict';

    const root = document.documentElement;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    const finePointer = window.matchMedia('(hover: hover) and (pointer: fine)');

    /* Guard against double-enhancement ---------------------------------- */
    const seen = new WeakSet();
    const once = (el, fn) => {
        if (seen.has(el)) return false;
        seen.add(el);
        fn(el);
        return true;
    };

    /* ---------------------------------------------------------------------
       1. BOOT FLAG — must run as early as possible so the CSS can safely
          start reveal targets at opacity 0 without breaking no-JS users.
       --------------------------------------------------------------------- */
    root.classList.add('hs-js');

    /* ---------------------------------------------------------------------
       Shared state
       --------------------------------------------------------------------- */
    let progressBar = null;
    let progressFill = null;
    let toTopBtn = null;
    let toTopRing = null;
    let navbar = null;
    let lastScroll = window.scrollY;
    let ticking = false;

    /* =====================================================================
       2. SCROLL PROGRESS BAR
       ===================================================================== */
    function ensureProgressBar() {
        if (progressBar) return;
        progressBar = document.createElement('div');
        progressBar.className = 'hs-progress';
        progressBar.setAttribute('aria-hidden', 'true');
        progressFill = document.createElement('i');
        progressBar.appendChild(progressFill);
        document.body.appendChild(progressBar);
    }

    function updateProgress() {
        const doc = document.documentElement;
        const max = doc.scrollHeight - window.innerHeight;
        const pct = max > 0 ? Math.min(100, (window.scrollY / max) * 100) : 0;
        if (progressFill) progressFill.style.width = pct.toFixed(2) + '%';
        if (toTopRing) {
            // 2πr with r=20 → 125.6
            toTopRing.style.strokeDashoffset = String(125.6 - (125.6 * pct) / 100);
        }
    }

    /* =====================================================================
       3. BACK-TO-TOP WITH PROGRESS RING
       ===================================================================== */
    function ensureToTop() {
        if (toTopBtn) return;
        toTopBtn = document.createElement('button');
        toTopBtn.type = 'button';
        toTopBtn.className = 'hs-totop';
        toTopBtn.setAttribute('aria-label', 'Back to top');
        toTopBtn.setAttribute('title', 'Back to top');
        toTopBtn.innerHTML =
            '<svg viewBox="0 0 46 46" aria-hidden="true">' +
            '<circle class="hs-ring-track"></circle>' +
            '<circle class="hs-ring-fill"></circle>' +
            '</svg><span aria-hidden="true">↑</span>';
        toTopBtn.addEventListener('click', () => {
            window.scrollTo({ top: 0, behavior: reduced.matches ? 'auto' : 'smooth' });
        });
        document.body.appendChild(toTopBtn);
        toTopRing = toTopBtn.querySelector('.hs-ring-fill');
    }

    function updateToTop() {
        if (!toTopBtn) return;
        toTopBtn.classList.toggle('hs-show', window.scrollY > 520);
    }

    /* =====================================================================
       4. NAVBAR AUTO-HIDE
       ===================================================================== */
    function bindNavbar() {
        navbar = document.querySelector('.navbar');
        if (!navbar || navbar.dataset.hsNav === '1') return;
        navbar.dataset.hsNav = '1';
    }

    function updateNavbar() {
        if (!navbar) return;
        const y = window.scrollY;
        const goingDown = y > lastScroll;
        const pastFold = y > 220;

        navbar.classList.toggle('hs-nav-solid', y > 12);
        // Never hide while a dropdown/drawer is open or the user is near the top
        const drawerOpen = document.querySelector('.mobile-drawer.is-open, .mobile-drawer[aria-expanded="true"]');
        if (!drawerOpen && pastFold && goingDown && !navbar.matches(':hover')) {
            navbar.classList.add('hs-nav-hidden');
        } else {
            navbar.classList.remove('hs-nav-hidden');
        }
        lastScroll = y;
    }

    /* Master scroll handler --------------------------------------------- */
    function onScroll() {
        if (ticking) return;
        ticking = true;
        requestAnimationFrame(() => {
            updateProgress();
            updateToTop();
            updateNavbar();
            ticking = false;
        });
    }

    /* =====================================================================
       5. STAGGERED SCROLL REVEAL
       ===================================================================== */
    const REVEAL_SELECTOR = [
        '.auth-shell', '.discovery-hero', '.gateway-card', '.hosp-card',
        '.home-shortcut', '.ops-card', '.report-card', '.care-card',
        '.access-card', '.triage-card', '.stat-card', '.directory-heading',
        '.home-shortcuts-section', '.home-help', '.ops-hero', '.table-wrap',
        'section.analytics-section', '.site-city-matches'
    ].join(',');

    let revealObserver = null;

    function initReveal() {
        const targets = document.querySelectorAll(REVEAL_SELECTOR);
        if (!targets.length) return;

        if (reduced.matches || !('IntersectionObserver' in window)) {
            targets.forEach((el) => {
                el.setAttribute('data-hs-reveal', '');
                el.classList.add('hs-revealed');
            });
            return;
        }

        if (!revealObserver) {
            revealObserver = new IntersectionObserver((entries, obs) => {
                // Stagger only within one visible batch, capped so long
                // lists never feel slow.
                let i = 0;
                entries.forEach((entry) => {
                    if (!entry.isIntersecting) return;
                    const el = entry.target;
                    obs.unobserve(el);
                    el.style.setProperty('--hs-delay', Math.min(i, 6) * 55 + 'ms');
                    const revealIndex = i;
                    i += 1;
                    requestAnimationFrame(() => {
                        if (window.HSMotion) window.HSMotion.reveal(el, revealIndex);
                        else el.classList.add('hs-revealed');
                    });
                });
            }, { threshold: 0.06, rootMargin: '0px 0px -6% 0px' });
        }

        targets.forEach((el) => {
            const fresh = once(el, () => el.setAttribute('data-hs-reveal', ''));
            if (fresh || !el.classList.contains('hs-revealed')) {
                revealObserver.observe(el);
            }
        });
    }

    /* =====================================================================
       6. POINTER SPOTLIGHT
       ===================================================================== */
    const SPOT_SELECTOR = [
        '.hosp-card', '.home-shortcut', '.ops-card', '.care-card',
        '.report-card', '.access-card', '.gateway-card', '.stat-card',
        '.triage-card', '.specialty-icon-btn'
    ].join(',');

    function bindSpotlight(el) {
        // Elevation is safe to add always: interactions.css gates every
        // :hover rule behind @media (hover:hover) and (pointer:fine), so
        // touch devices simply never see it and keep their tap behaviour.
        el.classList.add('hs-surface');
        // The cursor-tracking glow needs a real pointer — skip it otherwise.
        if (!finePointer.matches) return;
        el.classList.add('hs-spot');
        el.addEventListener(
            'pointermove',
            (e) => {
                const r = el.getBoundingClientRect();
                el.style.setProperty('--hs-mx', ((e.clientX - r.left) / r.width) * 100 + '%');
                el.style.setProperty('--hs-my', ((e.clientY - r.top) / r.height) * 100 + '%');
            },
            { passive: true }
        );
        el.addEventListener('pointerleave', () => {
            el.style.removeProperty('--hs-mx');
            el.style.removeProperty('--hs-my');
        });
    }

    /* =====================================================================
       7. BUTTONS — ripple + gentle magnetic pull
       ===================================================================== */
    const BTN_SELECTOR = '.btn, .specialty-icon-btn, .home-shortcut, .hs-totop';

    function bindRipple(el) {
        el.addEventListener('pointerdown', (e) => {
            if (reduced.matches) return;
            const r = el.getBoundingClientRect();
            const size = Math.max(r.width, r.height);
            const span = document.createElement('span');
            span.className = 'hs-ripple';
            span.style.width = span.style.height = size + 'px';
            span.style.left = e.clientX - r.left - size / 2 + 'px';
            span.style.top = e.clientY - r.top - size / 2 + 'px';
            el.appendChild(span);
            span.addEventListener('animationend', () => span.remove(), { once: true });
        });
    }

    function bindMagnet(el) {
        if (!finePointer.matches || reduced.matches) return;
        const STRENGTH = 4; // px — subtle on purpose
        el.addEventListener(
            'pointermove',
            (e) => {
                const r = el.getBoundingClientRect();
                const dx = (e.clientX - (r.left + r.width / 2)) / (r.width / 2);
                const dy = (e.clientY - (r.top + r.height / 2)) / (r.height / 2);
                el.style.setProperty('--hs-tx', (dx * STRENGTH).toFixed(2) + 'px');
                el.style.setProperty('--hs-ty', (dy * STRENGTH).toFixed(2) + 'px');
                el.style.transform = 'translate(var(--hs-tx), var(--hs-ty))';
            },
            { passive: true }
        );
        el.addEventListener('pointerleave', () => {
            el.style.removeProperty('--hs-tx');
            el.style.removeProperty('--hs-ty');
            el.style.transform = '';
        });
    }

    /* =====================================================================
       8. NUMBER MORPH — bed counters animating 5 → 4
       ===================================================================== */
    const NUM_SELECTOR = '.bed-count-num, .count-target, [data-hs-number]';

    function readNumber(el) {
        const raw = (el.textContent || '').trim();
        if (/unknown|n\/?a|—/i.test(raw)) return null;
        const n = parseInt(raw.replace(/[^\d-]/g, ''), 10);
        return Number.isNaN(n) ? null : n;
    }

    function morphTo(el, target) {
        const from = Number(el.dataset.hsValue ?? readNumber(el) ?? 0);
        if (from === target) return;

        el.dataset.hsValue = String(target);
        el.classList.remove('hs-num-down', 'hs-num-up');
        el.classList.add(target < from ? 'hs-num-down' : 'hs-num-up');

        // Delta badge
        if (!reduced.matches) {
            const badge = document.createElement('span');
            badge.className = 'hs-delta';
            badge.textContent = (target > from ? '+' : '') + (target - from);
            badge.style.color = target < from ? 'var(--primary)' : '#14663c';
            badge.style.left = '0.15rem';
            badge.style.top = '-0.15rem';
            if (getComputedStyle(el).position === 'static') el.style.position = 'relative';
            el.appendChild(badge);
            badge.addEventListener('animationend', () => badge.remove(), { once: true });
        }

        if (reduced.matches) {
            el.textContent = String(target);
            return;
        }

        const duration = 420;
        const start = performance.now();
        const step = (now) => {
            const p = Math.min((now - start) / duration, 1);
            const ease = 1 - Math.pow(1 - p, 3); // ease-out cubic
            el.textContent = String(Math.round(from + (target - from) * ease));
            if (p < 1) requestAnimationFrame(step);
            else el.textContent = String(target);
        };
        requestAnimationFrame(step);
    }

    function initNumbers() {
        document.querySelectorAll(NUM_SELECTOR).forEach((el) => {
            const fresh = once(el, () => {
                el.classList.add('hs-num');
                const v = readNumber(el);
                if (v !== null) el.dataset.hsValue = String(v);
            });
            if (fresh || el.dataset.hsValue === undefined) {
                const v = readNumber(el);
                if (v !== null) el.dataset.hsValue = String(v);
            }
        });
    }

    /* Watch for server-driven number changes (live updates, bed edits) --- */
    function watchNumbers() {
        if (!('MutationObserver' in window)) return;
        const obs = new MutationObserver((records) => {
            records.forEach((rec) => {
                const el = rec.target.nodeType === 1 ? rec.target : rec.target.parentElement;
                if (!el || !el.matches?.(NUM_SELECTOR)) return;
                const next = readNumber(el);
                if (next === null) return;
                const prev = Number(el.dataset.hsValue);
                if (Number.isNaN(prev) || prev === next) return;
                morphTo(el, next);
                const card = el.closest('.hosp-card, .ops-card, .care-card, .report-card');
                flash(card || el);
            });
        });
        document.querySelectorAll(NUM_SELECTOR).forEach((el) => {
            obs.observe(el, { childList: true, characterData: true, subtree: true });
        });
    }

    /* =====================================================================
       9. STATUS FLASH
       ===================================================================== */
    function flash(el) {
        if (!el || reduced.matches) return;
        el.classList.remove('hs-flash');
        // Force a reflow so the animation can restart
        void el.offsetWidth;
        el.classList.add('hs-flash');
        el.addEventListener('animationend', () => el.classList.remove('hs-flash'), { once: true });
    }

    const STATUS_SELECTOR = '.hs-status, .care-pill, .ops-pill, [data-hs-status]';

    function watchStatus() {
        if (!('MutationObserver' in window)) return;
        const obs = new MutationObserver((records) => {
            records.forEach((rec) => {
                const el = rec.target.nodeType === 1 ? rec.target : rec.target.parentElement;
                if (!el || !el.matches?.(STATUS_SELECTOR)) return;
                flash(el);
                const card = el.closest('.hosp-card, .ops-card, .care-card, .patient-booking-card');
                if (card) flash(card);
            });
        });
        document.querySelectorAll(STATUS_SELECTOR).forEach((el) => {
            obs.observe(el, { childList: true, characterData: true, subtree: true });
        });
    }

    /* =====================================================================
       10. INIT + RE-INIT AFTER DOM SWAPS
       ===================================================================== */
    function init() {
        ensureProgressBar();
        ensureToTop();
        bindNavbar();

        document.querySelectorAll(SPOT_SELECTOR).forEach((el) => once(el, bindSpotlight));
        document.querySelectorAll(BTN_SELECTOR).forEach((el) => {
            once(el, (node) => {
                bindRipple(node);
                if (node.classList.contains('btn')) bindMagnet(node);
            });
        });

        initReveal();
        initNumbers();

        onScroll();
    }

    /* Re-run when the main region is swapped by View Transitions or a
       live-update refresh. Debounced and idempotent. -------------------- */
    let rescanTimer = null;
    function scheduleRescan() {
        clearTimeout(rescanTimer);
        rescanTimer = setTimeout(init, 140);
    }

    function watchDom() {
        if (!('MutationObserver' in window)) return;
        const obs = new MutationObserver((records) => {
            const structural = records.some(
                (r) => r.type === 'childList' && (r.addedNodes.length || r.removedNodes.length)
            );
            if (structural) scheduleRescan();
        });
        obs.observe(document.body, { childList: true, subtree: true });
        // Also allow motion.js / live-updates.js to nudge us directly.
        window.addEventListener('hs:navigated', scheduleRescan);
    }

    /* Wiring ------------------------------------------------------------- */
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll, { passive: true });

    reduced.addEventListener('change', () => {
        if (reduced.matches) {
            revealObserver?.disconnect();
            document.querySelectorAll('[data-hs-reveal]').forEach((el) => el.classList.add('hs-revealed'));
        } else {
            init();
        }
    });

    // Expose a small public API
    window.HSInteractions = {
        init: scheduleRescan,
        flash,
        morphTo,
        get reduced() {
            return reduced.matches;
        }
    };

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => {
            init();
            watchNumbers();
            watchStatus();
            watchDom();
        });
    } else {
        init();
        watchNumbers();
        watchStatus();
        watchDom();
    }
})();
