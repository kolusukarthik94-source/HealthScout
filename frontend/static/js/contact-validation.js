/* Match server contact rules; reject invalid text instead of silently deleting it. */
(function (root) {
    'use strict';
    function normalize(kind, raw, maximum = 120, required = true) {
        const value = String(raw ?? '').trim().normalize('NFC');
        if (!value && !required) return '';
        if (kind === 'name') {
            const letters = (value.match(/\p{L}/gu) || []).length;
            const chars = [...value];
            const allowed = chars.every((c, i) => /[\p{L}\p{M} .’'\-]/u.test(c) ||
                (/[\u200c\u200d]/u.test(c) && i > 0 && i < chars.length - 1 &&
                 /[\p{L}\p{M}]/u.test(chars[i - 1]) && /[\p{L}\p{M}]/u.test(chars[i + 1])));
            if (chars.length < 2 || chars.length > maximum || letters < 2 || !allowed)
                throw Error(`Use 2–${maximum} characters with letters, spaces, apostrophes, hyphens or initials; no numbers or other symbols.`);
            return value.replace(/ +/g, ' ');
        }
        if (kind === 'email') {
            const parts = value.toLowerCase().split('@');
            const local = parts[0], domain = parts[1] || '', labels = domain.split('.');
            if (parts.length !== 2 || value.length > 254 || !local || local.length > 64 ||
                !/^[a-z0-9.!#$%&'*+/=?^_`{|}~\-]+$/.test(local) || local.startsWith('.') || local.endsWith('.') || local.includes('..') ||
                labels.length < 2 || !labels.every(label => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label)) ||
                !/^(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})$/.test(labels.at(-1)))
                throw Error('Enter a valid email address, for example name@example.com.');
            return value.toLowerCase();
        }
        const hospital = kind === 'hospital-phone';
        const error = hospital ? 'Enter an Indian mobile number or a landline with its full STD code, e.g. 040 23456789.' :
            'Enter a 10-digit Indian mobile number starting with 6, 7, 8 or 9; +91 is optional.';
        const fail = () => { throw Error(error); };
        if (value.length < 10 || value.length > 24 || !/^\+?[0-9 ()-]+$/.test(value)) fail();
        const opens = (value.match(/\(/g) || []).length, closes = (value.match(/\)/g) || []).length;
        if (opens !== closes || opens > 1 || (closes && value.indexOf(')') < value.indexOf('('))) fail();
        let digits = value.replace(/[^0-9]/g, '');
        if (value.startsWith('+') || (digits.length === 12 && digits.startsWith('91'))) {
            if (digits.length !== 12 || !digits.startsWith('91')) fail();
            digits = digits.slice(2);
        }
        if (/^[6-9][0-9]{9}$/.test(digits)) return digits;
        if (hospital) {
            const national = digits.length === 11 && digits.startsWith('0') ? digits.slice(1) : digits;
            if (/^[1-5][0-9]{9}$/.test(national)) return '0' + national;
        }
        fail();
    }
    root.HealthScoutValidation = {normalize};
    if (typeof module !== 'undefined') module.exports = {normalize};
    if (typeof document === 'undefined') return;
    const fields = [...document.querySelectorAll('[data-validate]')];
    fields.forEach((field, index) => {
        const hint = document.createElement('small');
        hint.className = 'field-hint';
        hint.textContent = field.dataset.validate === 'name' ? 'Letters in your language, spaces, initials, apostrophes and hyphens.' :
            field.dataset.validate === 'email' ? 'Use a complete address, e.g. name@example.com.' :
            field.dataset.validate === 'mobile' ? '10 digits starting with 6–9. You can include +91.' : 'Include the STD code for landlines, e.g. 040 23456789.';
        hint.id = `contact-hint-${index}`;
        const error = document.createElement('small');
        error.id = `contact-error-${index}`;
        error.className = 'field-error'; error.setAttribute('aria-live', 'polite');
        field.insertAdjacentElement('afterend', error);
        field.insertAdjacentElement('afterend', hint);
        field.setAttribute('aria-describedby', [field.getAttribute('aria-describedby'), hint.id, error.id].filter(Boolean).join(' '));
        let touched = false;
        function validate(show, clean = false) {
            let message = '';
            try {
                const value = normalize(field.dataset.validate, field.value, field.maxLength > 0 ? field.maxLength : 120, field.required);
                if (clean) field.value = value;
            } catch (e) { message = e.message; }
            field.setCustomValidity(message);
            error.textContent = show ? message : '';
            field.setAttribute('aria-invalid', show && message ? 'true' : 'false');
            return !message;
        }
        field.addEventListener('input', () => validate(touched));
        field.addEventListener('blur', () => { touched = true; validate(true, true); });
        field.addEventListener('invalid', () => { touched = true; validate(true); });
        field.contactValidate = () => validate(true, true);
        validate(false);
    });
    document.addEventListener('submit', event => {
        const invalid = [...event.target.querySelectorAll('[data-validate]')].filter(field => !field.contactValidate());
        if (invalid.length) {
            event.preventDefault(); event.stopImmediatePropagation(); invalid[0].reportValidity(); invalid[0].focus();
        }
    }, true);
})(typeof window === 'undefined' ? globalThis : window);
