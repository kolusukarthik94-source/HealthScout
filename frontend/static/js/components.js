/* ==========================================================================
   HealthScout · Component Runtime Layer
   File: frontend/static/js/components.js
   --------------------------------------------------------------------------
   Progressive enhancement runtime for HealthScout's modern components.
   Zero external dependencies. Pure vanilla ES2019+ JavaScript.
   Idempotent, re-initialisable, and fully reduced-motion aware.

   WHAT IT DOES:
     1. Toast Stack: programmatic accessible notifications with zero CLS
     2. Mobile Bottom Sheet: drawer navigation and filter panels
     3. Filter Bar: interactive chip state handling & event dispatch
     4. Copy-to-Clipboard: one-tap copying with toast confirmation
     5. Table Scroll Shadows: visual cue for horizontally overflowing tables
     6. Scroll-Spy: active navigation highlighting
     7. Live Re-init: automatically hooks into live-update DOM swaps

   PUBLIC API:
     window.HSComponents.init()
     window.HSComponents.toast({ title, message, type, duration })
     window.HSComponents.openBottomSheet(id)
     window.HSComponents.closeBottomSheet(id)
     window.HSComponents.copyToClipboard(text, label)
   ========================================================================== */
(() => {
    'use strict';

    const root = document.documentElement;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');

    /* Prevent duplicate event binding on re-scan */
    const seenElements = new WeakSet();
    const once = (el, fn) => {
        if (!el || seenElements.has(el)) return false;
        seenElements.add(el);
        fn(el);
        return true;
    };

    /* ==========================================================================
       1. FLOATING TOAST NOTIFICATION STACK
       ========================================================================== */
    let toastContainer = null;

    function getToastContainer() {
        if (!toastContainer || !document.body.contains(toastContainer)) {
            toastContainer = document.getElementById('hs-toast-container');
            if (!toastContainer) {
                toastContainer = document.createElement('div');
                toastContainer.id = 'hs-toast-container';
                toastContainer.className = 'hs-toast-container';
                toastContainer.setAttribute('role', 'region');
                toastContainer.setAttribute('aria-label', 'System notifications');
                document.body.appendChild(toastContainer);
            }
        }
        return toastContainer;
    }

    function showToast({ title = 'Notification', message = '', type = 'info', duration = 4200 } = {}) {
        const container = getToastContainer();
        const toast = document.createElement('div');
        toast.className = `hs-toast hs-toast-${type}`;
        toast.setAttribute('role', type === 'danger' || type === 'error' ? 'alert' : 'status');
        toast.setAttribute('aria-live', 'polite');

        // SVG Icon Mapping
        const icons = {
            success: '<svg viewBox="0 0 20 20" fill="currentColor" width="18" height="18"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd"/></svg>',
            warning: '<svg viewBox="0 0 20 20" fill="currentColor" width="18" height="18"><path fill-rule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clip-rule="evenodd"/></svg>',
            danger:  '<svg viewBox="0 0 20 20" fill="currentColor" width="18" height="18"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd"/></svg>',
            info:    '<svg viewBox="0 0 20 20" fill="currentColor" width="18" height="18"><path fill-rule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z" clip-rule="evenodd"/></svg>'
        };

        const iconMarkup = icons[type] || icons.info;

        toast.innerHTML = `
            <span class="hs-toast-icon" aria-hidden="true" style="color: var(--${type === 'danger' ? 'danger' : type === 'warning' ? 'warning' : type === 'success' ? 'success' : 'info'}); margin-top: 1px;">
                ${iconMarkup}
            </span>
            <div style="flex: 1;">
                <div class="hs-toast-title">${title}</div>
                ${message ? `<div class="hs-toast-msg">${message}</div>` : ''}
            </div>
            <button type="button" class="hs-toast-close" aria-label="Dismiss notification" style="background: none; border: none; color: var(--text-muted); cursor: pointer; padding: 2px; line-height: 1; font-size: 16px;">×</button>
            <div class="hs-toast-progress"></div>
        `;

        container.appendChild(toast);

        const progressBar = toast.querySelector('.hs-toast-progress');
        if (!reduced.matches && progressBar) {
            progressBar.style.transition = `transform ${duration}ms linear`;
            requestAnimationFrame(() => {
                progressBar.style.transform = 'scaleX(0)';
            });
        }

        let isDismissed = false;
        const dismiss = () => {
            if (isDismissed) return;
            isDismissed = true;
            toast.classList.add('is-leaving');
            setTimeout(() => {
                if (toast.parentNode) toast.parentNode.removeChild(toast);
            }, 240);
        };

        const timeoutId = setTimeout(dismiss, duration);

        const closeBtn = toast.querySelector('.hs-toast-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', () => {
                clearTimeout(timeoutId);
                dismiss();
            });
        }

        return toast;
    }

    /* ==========================================================================
       2. MOBILE BOTTOM SHEET MODAL
       ========================================================================== */
    function openBottomSheet(sheetId) {
        const sheet = document.getElementById(sheetId);
        if (!sheet) return;

        let backdrop = document.querySelector(`.hs-bottom-sheet-backdrop[data-target="${sheetId}"]`);
        if (!backdrop) {
            backdrop = document.createElement('div');
            backdrop.className = 'hs-bottom-sheet-backdrop';
            backdrop.setAttribute('data-target', sheetId);
            document.body.appendChild(backdrop);

            backdrop.addEventListener('click', () => closeBottomSheet(sheetId));
        }

        backdrop.classList.add('is-active');
        sheet.classList.add('is-active');
        sheet.setAttribute('aria-hidden', 'false');
        document.body.style.overflow = 'hidden';

        // Escape Key Listener
        const onKeyDown = (e) => {
            if (e.key === 'Escape') {
                closeBottomSheet(sheetId);
                document.removeEventListener('keydown', onKeyDown);
            }
        };
        document.addEventListener('keydown', onKeyDown);
    }

    function closeBottomSheet(sheetId) {
        const sheet = document.getElementById(sheetId);
        const backdrop = document.querySelector(`.hs-bottom-sheet-backdrop[data-target="${sheetId}"]`);

        if (sheet) {
            sheet.classList.remove('is-active');
            sheet.setAttribute('aria-hidden', 'true');
        }
        if (backdrop) {
            backdrop.classList.remove('is-active');
        }
        document.body.style.overflow = '';
    }

    /* ==========================================================================
       3. INTERACTIVE FILTER BAR (.hs-filter-bar)
       ========================================================================== */
    function initFilterBars() {
        document.querySelectorAll('.hs-filter-bar').forEach(bar => {
            once(bar, (b) => {
                b.querySelectorAll('.hs-filter-chip').forEach(chip => {
                    chip.addEventListener('click', () => {
                        const isMulti = b.getAttribute('data-multiselect') === 'true';
                        if (!isMulti) {
                            b.querySelectorAll('.hs-filter-chip').forEach(c => c.classList.remove('is-active'));
                            chip.classList.add('is-active');
                        } else {
                            chip.classList.toggle('is-active');
                        }

                        // Dispatch Filter Event
                        const activeValues = Array.from(b.querySelectorAll('.hs-filter-chip.is-active'))
                            .map(c => c.getAttribute('data-value') || c.textContent.trim());

                        b.dispatchEvent(new CustomEvent('hs:filter-change', {
                            bubbles: true,
                            detail: { values: activeValues, chip: chip }
                        }));
                    });
                });
            });
        });
    }

    /* ==========================================================================
       4. COPY-TO-CLIPBOARD WITH TOAST CONFIRMATION
       ========================================================================== */
    function initCopyButtons() {
        document.querySelectorAll('[data-copy], [data-copy-target]').forEach(btn => {
            once(btn, (b) => {
                b.addEventListener('click', async (e) => {
                    e.preventDefault();
                    let text = b.getAttribute('data-copy');
                    const targetSelector = b.getAttribute('data-copy-target');

                    if (!text && targetSelector) {
                        const targetEl = document.querySelector(targetSelector);
                        if (targetEl) text = targetEl.textContent.trim();
                    }

                    if (!text) return;

                    try {
                        if (navigator.clipboard && navigator.clipboard.writeText) {
                            await navigator.clipboard.writeText(text);
                        } else {
                            // Fallback for non-HTTPS or legacy contexts
                            const textArea = document.createElement('textarea');
                            textArea.value = text;
                            textArea.style.position = 'fixed';
                            textArea.style.left = '-9999px';
                            document.body.appendChild(textArea);
                            textArea.select();
                            document.execCommand('copy');
                            document.body.removeChild(textArea);
                        }

                        const label = b.getAttribute('data-copy-label') || 'Item';
                        showToast({
                            title: 'Copied to Clipboard',
                            message: `${label} copied successfully.`,
                            type: 'success',
                            duration: 3200
                        });

                        // Subtle Button Feedback
                        b.classList.add('is-copied');
                        setTimeout(() => b.classList.remove('is-copied'), 1500);
                    } catch (err) {
                        showToast({
                            title: 'Copy Failed',
                            message: 'Could not copy to clipboard. Please copy manually.',
                            type: 'danger',
                            duration: 3500
                        });
                    }
                });
            });
        });
    }

    /* ==========================================================================
       5. HORIZONTAL TABLE SCROLL INDICATOR
       ========================================================================== */
    function initTableScrollIndicators() {
        document.querySelectorAll('.hs-table-container, .table-wrap').forEach(wrap => {
            once(wrap, (w) => {
                const checkOverflow = () => {
                    const isOverflowing = w.scrollWidth > w.clientWidth;
                    w.classList.toggle('has-scroll-overflow', isOverflowing);
                };

                checkOverflow();
                window.addEventListener('resize', checkOverflow, { passive: true });

                w.addEventListener('scroll', () => {
                    const atEnd = w.scrollLeft + w.clientWidth >= w.scrollWidth - 8;
                    const atStart = w.scrollLeft <= 8;
                    w.classList.toggle('is-scrolled-middle', !atStart && !atEnd);
                    w.classList.toggle('is-scrolled-end', atEnd);
                }, { passive: true });
            });
        });
    }

    /* ==========================================================================
       6. SCROLL-SPY & ACTIVE LINK HIGHLIGHTING
       ========================================================================== */
    function initScrollSpy() {
        const sections = document.querySelectorAll('[data-scroll-section]');
        if (!sections.length) return;

        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    const id = entry.target.id;
                    document.querySelectorAll(`[data-scroll-link="${id}"]`).forEach(link => {
                        document.querySelectorAll('[data-scroll-link]').forEach(l => l.classList.remove('is-active'));
                        link.classList.add('is-active');
                    });
                }
            });
        }, { threshold: 0.35 });

        sections.forEach(sec => observer.observe(sec));
    }

    /* ==========================================================================
       7. MASTER INITIALIZER (Idempotent & Re-runnable)
       ========================================================================== */
    function init() {
        initFilterBars();
        initCopyButtons();
        initTableScrollIndicators();
        initScrollSpy();

        // Hook trigger buttons for bottom sheets
        document.querySelectorAll('[data-open-sheet]').forEach(btn => {
            once(btn, (b) => {
                b.addEventListener('click', (e) => {
                    e.preventDefault();
                    const targetId = b.getAttribute('data-open-sheet');
                    openBottomSheet(targetId);
                });
            });
        });
    }

    // Auto-boot on DOM ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

    // Automatically re-initialize on live-updates or View Transitions DOM swap
    document.addEventListener('hs:live-update', init);
    window.addEventListener('pageshow', init);

    /* Expose Public Interface */
    window.HSComponents = {
        init,
        toast: showToast,
        openBottomSheet,
        closeBottomSheet,
        copyToClipboard: (text, label) => {
            if (navigator.clipboard) {
                navigator.clipboard.writeText(text).then(() => {
                    showToast({ title: 'Copied', message: `${label || 'Text'} copied to clipboard.`, type: 'success' });
                });
            }
        }
    };
})();
