"""Shared contact constraints for account, booking and staff write paths."""
import re
import unicodedata


def validate_name(value, label='Name', maximum=120):
    if not isinstance(value, str):
        raise ValueError(f'{label} must be text.')
    value = unicodedata.normalize('NFC', value.strip())
    letters = sum(unicodedata.category(c).startswith('L') for c in value)
    allowed = all(unicodedata.category(c)[0] in 'LM' or c in " .'-’" or
                  (c in '\u200c\u200d' and 0 < i < len(value)-1 and
                   unicodedata.category(value[i-1])[0] in 'LM' and
                   unicodedata.category(value[i+1])[0] in 'LM') for i,c in enumerate(value))
    if not 2 <= len(value) <= maximum or letters < 2 or not allowed:
        raise ValueError(f'{label}: use 2–{maximum} characters with letters, spaces, apostrophes, hyphens or initials; no numbers or other symbols.')
    return re.sub(' +', ' ', value)


def validate_email(value, required=True):
    if value is None and not required:
        return None
    if not isinstance(value, str):
        raise ValueError('Enter a valid email address, for example name@example.com.')
    value = value.strip().lower()
    if not value and not required:
        return None
    local, separator, domain = value.partition('@')
    labels = domain.split('.')
    local_ok = (1 <= len(local) <= 64 and not local.startswith('.') and not local.endswith('.')
                and '..' not in local and re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+", local))
    domain_ok = (len(labels) >= 2 and all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part) for part in labels)
                 and re.fullmatch(r'(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})', labels[-1]))
    if len(value) > 254 or not separator or not local_ok or not domain_ok:
        raise ValueError('Enter a valid email address, for example name@example.com.')
    return value


def normalize_phone(value, *, hospital=False):
    message = ('Enter an Indian mobile number or a landline with its full STD code (for example 040 23456789).'
               if hospital else 'Enter a 10-digit Indian mobile number starting with 6, 7, 8 or 9; +91 is optional.')
    if not isinstance(value, str):
        raise ValueError(message)
    value = value.strip()
    if not 10 <= len(value) <= 24 or not re.fullmatch(r'\+?[0-9 ()-]+', value):
        raise ValueError(message)
    # Parentheses may enclose a prefix, but unmatched/repeated punctuation is invalid.
    if value.count('(') != value.count(')') or value.count('(') > 1 or (')' in value and value.index(')') < value.index('(')):
        raise ValueError(message)
    digits = re.sub(r'[^0-9]', '', value)
    international = value.startswith('+') or (len(digits) == 12 and digits.startswith('91'))
    if international:
        if len(digits) != 12 or not digits.startswith('91'):
            raise ValueError(message)
        digits = digits[2:]
    if re.fullmatch(r'[6-9][0-9]{9}', digits):
        return digits
    if hospital:
        national = digits[1:] if len(digits) == 11 and digits.startswith('0') else digits
        if re.fullmatch(r'[1-5][0-9]{9}', national):
            return '0' + national
    raise ValueError(message)
