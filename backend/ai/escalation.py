"""Grounded multilingual escalation draft generator from real database issue records."""
from __future__ import annotations

from typing import Dict

from django.utils import timezone
from issues.constants import CANONICAL_CATEGORY_SPECS, DEFAULT_SLA_DAYS, SLA_DAYS_BY_CATEGORY
from issues.models import Issue

from .language import LANGUAGE_LABELS
from .routing import suggest_routing

ESCALATION_MODEL_VERSION = 'escalation-template-v1.0'
SUPPORTED_ESCALATION_LANGUAGES = ('en', 'hi', 'gu')

CATEGORY_LABELS_BY_LANG: Dict[str, Dict[str, str]] = {
    'en': {slug: spec['name'] for slug, spec in CANONICAL_CATEGORY_SPECS.items()},
    'hi': {
        'road_pothole': 'सड़क एवं गड्ढा',
        'garbage': 'कचरा एवं स्वच्छता',
        'water_drainage': 'पानी एवं जल निकासी',
        'streetlight': 'स्ट्रीटलाइट',
    },
    'gu': {
        'road_pothole': 'રસ્તો અને ખાડા',
        'garbage': 'કચરો અને સફાઈ',
        'water_drainage': 'પાણી અને ગટર',
        'streetlight': 'સ્ટ્રીટલાઈટ',
    },
}


def _format_age(created_at, lang: str) -> tuple[int, str]:
    now = timezone.now()
    delta = now - created_at
    total_hours = max(0, int(delta.total_seconds() // 3600))
    days = total_hours // 24
    if days >= 1:
        if lang == 'hi':
            return days, f'{days} दिन'
        if lang == 'gu':
            return days, f'{days} દિવસ'
        return days, f'{days} {"day" if days == 1 else "days"}'
    if lang == 'hi':
        return 0, f'{total_hours} घंटे'
    if lang == 'gu':
        return 0, f'{total_hours} કલાક'
    return 0, f'{total_hours} {"hour" if total_hours == 1 else "hours"}'


def _format_sla(issue: Issue, sla_days: int, lang: str) -> tuple[str, str]:
    if not issue.sla_due_at:
        if lang == 'hi':
            return 'not_set', f'निर्धारित नहीं (श्रेणी लक्ष्य: {sla_days} दिन)'
        if lang == 'gu':
            return 'not_set', f'નક્કી કરેલ નથી (કેટેગરી લક્ષ્ય: {sla_days} દિવસ)'
        return 'not_set', f'Not set (category target: {sla_days} days)'

    now = timezone.now()
    diff_hours = (issue.sla_due_at - now).total_seconds() / 3600.0
    due_str = issue.sla_due_at.strftime('%Y-%m-%d %H:%M UTC')

    if issue.status in ('resolved', 'closed'):
        if lang == 'hi':
            return 'completed', f'समाधान/बंद ({due_str} लक्ष्य)'
        if lang == 'gu':
            return 'completed', f'ઉકેલાયેલ/બંધ ({due_str} લક્ષ્ય)'
        return 'completed', f'Resolved/closed (target was {due_str})'

    if diff_hours < 0:
        overdue_days = max(1, int(abs(diff_hours) // 24)) if abs(diff_hours) >= 24 else 0
        if lang == 'hi':
            detail = f'{overdue_days} दिन' if overdue_days else f'{max(1, int(abs(diff_hours)))} घंटे'
            return 'breached', f'SLA समय-सीमा पार ({detail} की देरी, लक्ष्य तिथि: {due_str})'
        if lang == 'gu':
            detail = f'{overdue_days} દિવસ' if overdue_days else f'{max(1, int(abs(diff_hours)))} કલાક'
            return 'breached', f'SLA સમયમર્યાદા પૂર્ણ થઈ ગઈ ({detail} વિલંબ, લક્ષ્ય: {due_str})'
        detail = f'{overdue_days}d overdue' if overdue_days else f'{max(1, int(abs(diff_hours)))}h overdue'
        return 'breached', f'SLA breached ({detail}; due {due_str})'

    if diff_hours <= 24:
        hrs = max(1, int(diff_hours))
        if lang == 'hi':
            return 'due_soon', f'24 घंटे में देय ({hrs} घंटे शेष, लक्ष्य: {due_str})'
        if lang == 'gu':
            return 'due_soon', f'24 કલાકમાં પૂર્ણ થશે ({hrs} કલાક બાકી, લક્ષ્ય: {due_str})'
        return 'due_soon', f'Due soon ({hrs}h remaining; target {due_str})'

    rem_days = max(1, int(diff_hours // 24))
    if lang == 'hi':
        return 'within_target', f'लक्ष्य के भीतर ({rem_days} दिन शेष, लक्ष्य: {due_str})'
    if lang == 'gu':
        return 'within_target', f'લક્ષ્યની અંદર ({rem_days} દિવસ બાકી, લક્ષ્ય: {due_str})'
    return 'within_target', f'Within target ({rem_days}d remaining; due {due_str})'


def generate_escalation_draft(*, issue: Issue, language: str = 'en') -> Dict[str, object]:
    """Build an editable, strictly grounded escalation draft from DB fields only."""
    lang = (language or 'en').strip().lower()
    if lang not in SUPPORTED_ESCALATION_LANGUAGES:
        raise ValueError('Unsupported language. Choose en, hi, or gu.')

    short_ref = f'Issue #{str(issue.id)[:8]}'
    cat_slug = issue.category.slug if issue.category else 'road_pothole'
    cat_label = CATEGORY_LABELS_BY_LANG[lang].get(
        cat_slug,
        issue.category.name if issue.category else cat_slug,
    )

    area = (issue.area or '').strip()
    address = (issue.address or '').strip()
    loc_parts = [part for part in (area, address) if part]
    coords = issue.coordinates
    if coords:
        coord_str = f"({coords['latitude']:.5f}, {coords['longitude']:.5f})"
        loc_parts.append(coord_str)
    location_text = ', '.join(loc_parts) if loc_parts else (
        'स्थान दर्ज नहीं' if lang == 'hi' else 'સ્થળ નોંધાયેલ નથી' if lang == 'gu' else 'Location not specified'
    )

    age_days, age_label = _format_age(issue.created_at, lang)
    supporter_count = issue.supports.count()
    sla_days = SLA_DAYS_BY_CATEGORY.get(cat_slug, DEFAULT_SLA_DAYS)
    sla_status, sla_label = _format_sla(issue, sla_days, lang)

    routing = suggest_routing(category=cat_slug, area=area, address=address)
    authority = str(routing['authority']) if routing.get('matched') and routing.get('authority') else None
    department = str(routing['department']) if routing.get('matched') and routing.get('department') else None

    authority_localized = authority
    if authority:
        if lang == 'hi':
            if 'Gandhinagar' in authority:
                authority_localized = 'गांधीनगर नगर निगम (GMC)'
            elif 'Ahmedabad' in authority:
                authority_localized = 'अहमदाबाद नगर निगम (AMC)'
        elif lang == 'gu':
            if 'Gandhinagar' in authority:
                authority_localized = 'ગાંધીનગર મ્યુનિસિપલ કોર્પોરેશન (GMC)'
            elif 'Ahmedabad' in authority:
                authority_localized = 'અમદાવાદ મ્યુનિસિપલ કોર્પોરેશન (AMC)'

    assigned_to_name = None
    if issue.assigned_to:
        assigned_to_name = (issue.assigned_to.get_full_name() or '').strip() or issue.assigned_to.username
    official_token = (issue.official_token or '').strip() or None

    if lang == 'hi':
        authority_line = (
            f'{authority_localized} — {department}'
            if authority and department
            else 'स्थानीय नगर प्राधिकरण (सत्यापित तालिका से बाहर; कृपया संबंधित विभाग स्वयं चुनें)'
        )
        officer_line = assigned_to_name or 'अभी तक किसी अधिकारी को आवंटित नहीं'
        token_line = official_token or 'अभी तक जारी नहीं'
        subject = f'नागरिक शिकायत अनुवर्ती कार्रवाई ({short_ref}): {cat_label} — {issue.title[:80]}'
        body = (
            f'सेवा में,\n'
            f'{authority_line}\n\n'
            f'विषय: {short_ref} के संबंध में समयबद्ध कार्रवाई का अनुरोध ({cat_label})\n\n'
            f'महोदय/महोदया,\n'
            f'मैं नीचे दिए गए सार्वजनिक नागरिक मुद्दे पर आपका ध्यान आकर्षित करना चाहता/चाहती हूँ:\n\n'
            f'- शिकायत संदर्भ: {short_ref} (ID: {issue.id})\n'
            f'- शीर्षक: {issue.title}\n'
            f'- श्रेणी: {cat_label} | प्राथमिकता: {issue.priority} | वर्तमान स्थिति: {issue.status}\n'
            f'- स्थान: {location_text}\n'
            f'- रिपोर्ट की आयु: {age_label}\n'
            f'- नागरिक समर्थन: {supporter_count} नागरिक समर्थक\n'
            f'- SLA स्थिति: {sla_label}\n'
            f'- आवंटित अधिकारी: {officer_line}\n'
            f'- आधिकारिक संदर्भ टोकन: {token_line}\n\n'
            f'विवरण: {issue.description}\n\n'
            f'कृपया इस मुद्दे की समीक्षा कर अद्यतन स्थिति साझा करने का कष्ट करें।\n'
            f'भवदीय,\n'
            f'नागरिक'
        )
        disclaimer = (
            'यह ड्राफ्ट केवल लाइव डेटाबेस विवरण से बनाया गया है। कोई अधिकारी नाम या टोकन कल्पित नहीं है; '
            'कृपया जांचकर स्वयं कॉपी और सबमिट करें।'
        )
    elif lang == 'gu':
        authority_line = (
            f'{authority_localized} — {department}'
            if authority and department
            else 'સ્થાનિક મ્યુનિસિપલ સત્તામંડળ (મેન્યુઅલ વિભાગ પસંદગી જરૂરી)'
        )
        officer_line = assigned_to_name or 'હજી સુધી કોઈ અધિકારીને સોંપવામાં આવેલ નથી'
        token_line = official_token or 'હજી સુધી જારી કરાયેલ નથી'
        subject = f'નાગરિક ફરિયાદ ફોલો-અપ ({short_ref}): {cat_label} — {issue.title[:80]}'
        body = (
            f'પ્રતિ,\n'
            f'{authority_line}\n\n'
            f'વિષય: {short_ref} અંગે તાત્કાલિક સમીક્ષા અને કાર્યવાહી માટે વિનંતી ({cat_label})\n\n'
            f'શ્રીમાન/શ્રીમતી,\n'
            f'નીચેની નોંધાયેલી જાહેર ફરિયાદ પર ધ્યાન આપવા વિનંતી છે:\n\n'
            f'- ફરિયાદ સંદર્ભ: {short_ref} (ID: {issue.id})\n'
            f'- શીર્ષક: {issue.title}\n'
            f'- કેટેગરી: {cat_label} | અગ્રતા: {issue.priority} | હાલની સ્થિતિ: {issue.status}\n'
            f'- સ્થળ: {location_text}\n'
            f'- ફરિયાદનો સમયગાળો: {age_label}\n'
            f'- નાગરિક સમર્થન: {supporter_count} નાગરિકોનું સમર્થન\n'
            f'- SLA સ્થિતિ: {sla_label}\n'
            f'- સોંપાયેલ અધિકારી: {officer_line}\n'
            f'- સત્તાવાર ટોકન: {token_line}\n\n'
            f'- વિગત: {issue.description}\n\n'
            f'કૃપા કરીને આ ફરિયાદની સ્થિતિ તપાસીને યોગ્ય કાર્યવાહી કરવા વિનંતી.\n'
            f'આપનો વિશ્વાસુ,\n'
            f'નાગરિક'
        )
        disclaimer = (
            'આ ડ્રાફ્ટ માત્ર લાઇવ ડેટાબેઝ માહિતી પર આધારિત છે. કોઈ અધિકારી કે ટોકન ઉમેરેલ નથી; '
            'કૃપા કરીને ચકાસીને જાતે કોપી અને સબમિટ કરો.'
        )
    else:
        authority_line = (
            f'{authority} — {department}'
            if authority and department
            else 'Local Municipal Authority (area outside seeded GMC/AMC directory; select local department manually)'
        )
        officer_line = assigned_to_name or 'Not yet assigned'
        token_line = official_token or 'Not yet issued'
        subject = f'Civic Issue Escalation ({short_ref}): {cat_label} — {issue.title[:80]}'
        body = (
            f'To,\n'
            f'{authority_line}\n\n'
            f'Subject: Follow-up on {short_ref} ({cat_label}) — {issue.title}\n\n'
            f'Respected Sir/Madam,\n'
            f'I am writing to request review and action on the following verified civic issue record:\n\n'
            f'- Reference: {short_ref} (ID: {issue.id})\n'
            f'- Category: {cat_label} | Priority: {issue.priority} | Current status: {issue.status}\n'
            f'- Location: {location_text}\n'
            f'- Issue age: {age_label}\n'
            f'- Community backing: {supporter_count} {"supporter" if supporter_count == 1 else "supporters"}\n'
            f'- SLA status: {sla_label}\n'
            f'- Assigned official: {officer_line}\n'
            f'- Official reference token: {token_line}\n\n'
            f'Details: {issue.description}\n\n'
            f'Kindly inspect this matter and update the public issue status accordingly.\n'
            f'Sincerely,\n'
            f'Concerned Citizen'
        )
        disclaimer = (
            'Generated strictly from live database fields; no officer name or token was invented. '
            'Review, copy, and submit manually — this tool never dispatches messages automatically.'
        )

    return {
        'issue_id': str(issue.id),
        'short_ref': short_ref,
        'language': lang,
        'language_label': LANGUAGE_LABELS.get(lang, 'English'),
        'model_version': ESCALATION_MODEL_VERSION,
        'subject': subject,
        'body': body,
        'disclaimer': disclaimer,
        'facts_used': {
            'category': cat_slug,
            'category_label': cat_label,
            'location': location_text,
            'age_days': age_days,
            'age_label': age_label,
            'supporter_count': supporter_count,
            'sla_status': sla_status,
            'sla_days': sla_days,
            'sla_due_at': issue.sla_due_at.isoformat() if issue.sla_due_at else None,
            'authority': authority,
            'department': department,
            'routing_source': routing.get('source') if routing.get('matched') else None,
            'assigned_to': assigned_to_name,
            'official_token': official_token,
        },
    }
