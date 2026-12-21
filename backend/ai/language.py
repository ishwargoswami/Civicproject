"""Script-based + Hinglish language detection and conservative text cleanup."""
from __future__ import annotations

import re
from typing import Dict

# Strong Hinglish / Romanized Hindi-Gujarati tokens that do not collide with
# normal English words.
HINGLISH_MARKERS = {
    'gadda', 'gaddhe', 'gaddha', 'khaada', 'khadda', 'sadak', 'rasto', 'rasta',
    'kachra', 'kachro', 'kooda', 'paani', 'pani', 'nala', 'nali', 'naala',
    'gatar', 'gutter', 'badbu', 'gandagi', 'ganda', 'gandi', 'khamba', 'tuta',
    'tutey', 'tuti', 'toot', 'andhera', 'nahi', 'nhi', 'nathi', 'hai', 'hain',
    'chhe', 'mein', 'raha', 'rahi', 'rahe', 'gaya', 'gayi', 'gaye', 'karo',
    'ukhad', 'dhans', 'bijli', 'batti', 'safai', 'bahar', 'beech', 'piche',
    'peeche', 'neeche', 'upar', 'paas', 'bahut', 'kharab', 'chalu', 'jama',
    'bhar', 'beh', 'jhatke', 'jhatka', 'nukkad', 'gali', 'mohalle', 'chauraha',
    'chowk', 'jalbharao', 'sariya', 'malba', 'paanch', 'chaar', 'teen', 'ek',
    'hafta', 'hafte', 'subah', 'shaam', 'raat', 'raaton', 'baarish', 'hawa',
    'jaali', 'dhakkan', 'bohot', 'bhari', 'padi', 'pada', 'pade', 'kyun',
}

LANGUAGE_LABELS = {
    'en': 'English',
    'hi': 'Hindi',
    'gu': 'Gujarati',
    'hinglish': 'Hinglish',
}


def detect_language(text: str) -> str:
    """Detect whether text is Hindi (Devanagari), Gujarati, Hinglish, or English."""
    if not text or not text.strip():
        return 'en'

    devanagari_count = sum(1 for ch in text if '\u0900' <= ch <= '\u097f')
    gujarati_count = sum(1 for ch in text if '\u0a80' <= ch <= '\u0aff')

    if gujarati_count >= 2 or (gujarati_count > 0 and gujarati_count >= devanagari_count):
        return 'gu'
    if devanagari_count >= 2 or devanagari_count > 0:
        return 'hi'

    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    if not tokens:
        return 'en'

    hits = sum(1 for tok in tokens if tok in HINGLISH_MARKERS)
    # Require >= 2 markers or >= 1 marker on short utterances to avoid false triggers
    if hits >= 2 or (hits == 1 and len(tokens) <= 5):
        return 'hinglish'
    return 'en'


def _normalize_whitespace(value: str) -> str:
    return re.sub(r'\s+', ' ', (value or '').strip())


def _smart_title_case(line: str) -> str:
    """Title-case Latin words conservatively while keeping Indic scripts intact."""
    minor_words = {'a', 'an', 'and', 'at', 'by', 'for', 'in', 'of', 'on', 'or', 'the', 'to', 'near', 'with'}
    words = line.split(' ')
    out = []
    for idx, word in enumerate(words):
        if not word:
            continue
        # Preserve all-caps acronyms (LED, GMC, AMC, GPS) and non-ASCII scripts
        if word.isupper() and len(word) >= 2:
            out.append(word)
            continue
        if any(ord(ch) > 127 for ch in word):
            out.append(word)
            continue
        lower = word.lower()
        if idx > 0 and lower in minor_words:
            out.append(lower)
        else:
            out.append(lower[0].upper() + lower[1:])
    return ' '.join(out)


def suggest_clean_text(title: str = '', description: str = '') -> Dict[str, str]:
    """Produce cleaned title/description suggestions strictly from supplied text."""
    clean_desc = _normalize_whitespace(description)
    clean_title = _normalize_whitespace(title)

    source_for_title = clean_title
    if not source_for_title and clean_desc:
        first_clause = re.split(r'[.!?\n]+', clean_desc, maxsplit=1)[0].strip()
        if len(first_clause) > 75:
            cut = first_clause[:75].rsplit(' ', 1)[0].strip()
            source_for_title = cut or first_clause[:75]
        else:
            source_for_title = first_clause

    suggested_title = _smart_title_case(source_for_title).rstrip(' .') if source_for_title else ''
    suggested_description = clean_desc
    if suggested_description and suggested_description[0].isascii() and suggested_description[0].islower():
        suggested_description = suggested_description[0].upper() + suggested_description[1:]

    detected = detect_language(f'{clean_title} {clean_desc}'.strip())
    return {
        'language': detected,
        'language_label': LANGUAGE_LABELS.get(detected, 'English'),
        'suggested_title': suggested_title,
        'suggested_description': suggested_description,
    }
