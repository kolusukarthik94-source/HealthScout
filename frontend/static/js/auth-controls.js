/* Progressive enhancement: native forms and password managers keep control. */
(() => {
    const form = document.querySelector('.auth-form');
    if (!form) return;
    const field = form.querySelector('input[type="password"]');
    const toggle = form.querySelector('[data-password-toggle]');
    if (field && toggle) {
        const update = () => {
            const key = field.type === 'password' ? 'showPassword' : 'hidePassword';
            toggle.textContent = TRANSLATIONS[document.documentElement.lang]?.[key] || TRANSLATIONS.en[key];
            toggle.setAttribute('aria-pressed', String(field.type === 'text'));
        };
        toggle.hidden = false;
        toggle.addEventListener('click', () => {
            field.type = field.type === 'password' ? 'text' : 'password';
            update();
        });
        document.addEventListener('healthscout:language', update);
        // Returning through browser history must not leave a password exposed.
        window.addEventListener('pageshow', () => { field.type = 'password'; update(); });
        form.addEventListener('submit', () => { field.type = 'password'; update(); });
        update();
    }
    const error = document.getElementById('authError');
    if (error) error.focus();
})();
