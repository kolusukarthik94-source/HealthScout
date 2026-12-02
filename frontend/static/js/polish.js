/* Progressive enhancements; native links and server filters remain authoritative. */
(() => {
    'use strict';
    const label = (key, fallback) => TRANSLATIONS[document.documentElement.lang]?.[key] || fallback;
    const routine = document.getElementById('routineFilters');
    if (routine) {
        const original = new URLSearchParams(new FormData(routine)).toString();
        const changed = () => {
            document.getElementById('filterPending').hidden =
                new URLSearchParams(new FormData(routine)).toString() === original;
        };
        routine.addEventListener('input', changed);
        routine.addEventListener('change', changed);
    }
    // Navigation forms use the browser's GET lifecycle. No parallel filter fetches
    // can race the existing 30-second availability refresh or expose patient data.
    document.querySelectorAll('form[method="get" i]').forEach(form => {
        form.addEventListener('submit', () => form.setAttribute('aria-busy', 'true'));
    });
    window.addEventListener('pageshow', () => {
        document.querySelectorAll('form[method="get" i]').forEach(form => form.removeAttribute('aria-busy'));
    });
    document.querySelectorAll('.nav-link.active, .mobile-drawer .active-mobile, .ops-tabs .selected, .specialty-icon-btn.active').forEach(link => link.setAttribute('aria-current', 'page'));
    document.querySelectorAll('.data-table-container').forEach(container => {
        container.tabIndex = 0;
        container.setAttribute('role', 'region');
        container.setAttribute('aria-label', label('scrollableTable', 'Scrollable data table'));
    });
})();
