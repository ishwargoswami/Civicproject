"""Grounded multi-lingual Civic Assistant backed by live DB context, SLA constants, and routing."""
from __future__ import annotations

import math
import time
from typing import Dict, List, Optional, Tuple

from django.db.models import Count

from issues.constants import CANONICAL_CATEGORY_SPECS, OPEN_STATUSES
from issues.models import Issue
from issues.services import haversine_meters

from .classifier import get_classifier
from .language import detect_language
from .providers import get_llm_provider
from .routing import detect_supported_city, suggest_routing

ASSISTANT_MODEL_VERSION = 'grounded-assistant-v1.0'

INTENT_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    'my_issues': (
        'my issue', 'my issues', 'my report', 'my reports', 'reported by me',
        'mera issue', 'mere issues', 'meri complaint', 'meri shikayat', 'kitne issue',
        'मेरी शिकायत', 'मेरा मुद्दा', 'मेरे मुद्दे', 'મારી ફરિયાદ', 'મારા પ્રશ્નો', 'મારી સમસ્યા',
    ),
    'nearby_issues': (
        'nearby', 'near me', 'around me', 'aaspas', 'aas paas', 'paas mein',
        'पास में', 'आसपास', 'નજીક', 'આસપાસ',
    ),
    'sla_lookup': (
        'sla', 'how long', 'deadline', 'days', 'timeline target', 'kitne din',
        'kitna time', 'samay', 'कब तक', 'कितने दिन', 'સમય', 'કેટલા દિવસ',
    ),
    'routing_lookup': (
        'department', 'authority', 'gmc', 'amc', 'who handles', 'routing',
        'municipal', 'corporation', 'vibhag', 'kaun', 'किस विभाग', 'कहाँ जाएगा', 'કયો વિભાગ',
    ),
    'report_issue': (
        'report', 'submit', 'new issue', 'complain', 'complaint', 'kaise kare',
        'रिपोर्ट', 'शिकायत दर्ज', 'ફરિયાદ નોંધાવવી',
    ),
    'track_verify': (
        'track', 'status', 'verify', 'verification', 'before', 'after', 'reopen',
        'support', 'सत्यापित', 'स्थिति', 'ચકાસણી', 'સ્થિતિ',
    ),
    'account': (
        'account', 'profile', 'password', 'settings', 'notification', 'whatsapp',
        'सेटिंग', 'प्रोफाइल', 'સેટિંગ્સ',
    ),
}


def detect_assistant_intent(message: str) -> str:
    lowered = (message or '').lower()
    for intent, markers in INTENT_KEYWORDS.items():
        if any(marker in lowered for marker in markers):
            return intent
    return 'general'


def _format_sla_summary(lang: str) -> str:
    lines = [
        f"- {spec['name']}: {spec['sla_days']} days"
        for spec in CANONICAL_CATEGORY_SPECS.values()
    ]
    joined = '\n'.join(lines)
    if lang == 'hi':
        return (
            'वर्तमान श्रेणीवार लक्ष्य समय-सीमा (अनुमानित दिशानिर्देश, गारंटी नहीं):\n'
            f'{joined}'
        )
    if lang == 'gu':
        return (
            'દરેક કેટેગરી માટે લક્ષ્યાંક સમયમર્યાદા (અંદાજિત માર્ગદર્શિકા, ગેરંટી નથી):\n'
            f'{joined}'
        )
    return (
        'Configured category target SLAs (from live platform constants — advisory targets, not fixed guarantees):\n'
        f'{joined}'
    )


def _format_my_issues_response(user, lang: str) -> Tuple[str, Dict[str, object]]:
    if not user or not getattr(user, 'is_authenticated', False):
        if lang == 'hi':
            return 'अपनी रिपोर्ट की गई समस्याएं देखने के लिए कृपया पहले साइन इन करें।', {'authenticated': False}
        if lang == 'gu':
            return 'તમારી નોંધાયેલી ફરિયાદો જોવા માટે કૃપા કરીને પહેલા સાઇન ઇન કરો.', {'authenticated': False}
        return (
            'Please sign in to see your reported issue counts and current statuses.',
            {'authenticated': False},
        )

    qs = Issue.objects.filter(reported_by=user).order_by('-created_at')
    total = qs.count()
    if total == 0:
        return (
            f'You ({user.get_full_name() or user.email}) have reported 0 issues so far. '
            'Use Report Issue (/dashboard/issues/new) when you want to submit one.',
            {'authenticated': True, 'total': 0},
        )

    status_rows = list(qs.values('status').annotate(cnt=Count('id')).order_by('status'))
    status_counts = {row['status']: row['cnt'] for row in status_rows}
    breakdown = ', '.join(f'{k}: {v}' for k, v in status_counts.items())
    latest = [
        f"- Issue #{str(item.id)[:8]} ({item.status}): {item.title[:60]}"
        for item in qs[:3]
    ]
    summary = (
        f'You have reported {total} {"issue" if total == 1 else "issues"} ({breakdown}).\n'
        'Latest:\n' + '\n'.join(latest)
    )
    return summary, {'authenticated': True, 'total': total, 'by_status': status_counts}


def _format_nearby_response(
    *,
    message: str,
    latitude: Optional[float],
    longitude: Optional[float],
    area_hint: str = '',
) -> Tuple[str, Dict[str, object]]:
    open_qs = Issue.objects.select_related('category').filter(status__in=OPEN_STATUSES)

    if latitude is not None and longitude is not None and not (latitude == 0.0 and longitude == 0.0):
        radius_m = 2000.0
        lat_delta = radius_m / 111_000.0
        cos_lat = max(abs(math.cos(math.radians(latitude))), 0.01)
        lng_delta = radius_m / (111_000.0 * cos_lat)
        candidates = (
            open_qs.annotate(supporters=Count('supports', distinct=True))
            .filter(
                latitude__isnull=False,
                longitude__isnull=False,
                latitude__range=(latitude - lat_delta, latitude + lat_delta),
                longitude__range=(longitude - lng_delta, longitude + lng_delta),
            )
            .exclude(latitude=0, longitude=0)
        )
        matched = []
        for item in candidates:
            dist = haversine_meters(latitude, longitude, float(item.latitude), float(item.longitude))
            if dist <= radius_m:
                matched.append((dist, item))
        matched.sort(key=lambda pair: pair[0])
        if not matched:
            return (
                'No open issues are pinned within 2 km of your shared location right now.',
                {'nearby_count': 0, 'mode': 'coords'},
            )
        lines = [
            f'- Issue #{str(item.id)[:8]} ({round(dist)}m, {item.status}, {item.supporters} support): {item.title[:60]}'
            for dist, item in matched[:3]
        ]
        return (
            f'Found {len(matched)} open {"issue" if len(matched) == 1 else "issues"} within 2 km:\n' + '\n'.join(lines),
            {'nearby_count': len(matched), 'mode': 'coords'},
        )

    area = (area_hint or '').strip()
    if not area:
        detected_city = detect_supported_city(address=message)
        if detected_city:
            area = detected_city

    if area:
        area_qs = open_qs.filter(area__icontains=area)[:5]
        count = open_qs.filter(area__icontains=area).count()
        if count == 0:
            return (
                f'There are currently 0 open issues matching "{area}" in the database.',
                {'nearby_count': 0, 'mode': 'area', 'area': area},
            )
        lines = [
            f'- Issue #{str(item.id)[:8]} ({item.status}): {item.title[:60]}'
            for item in area_qs[:3]
        ]
        return (
            f'Found {count} open {"issue" if count == 1 else "issues"} near "{area}":\n' + '\n'.join(lines),
            {'nearby_count': count, 'mode': 'area', 'area': area},
        )

    total_open = open_qs.count()
    return (
        f'There are {total_open} open issues platform-wide right now. '
        'Open Issue Map (/dashboard/maps) or mention an area name (e.g. Gandhinagar or Navrangpura) to narrow it down.',
        {'total_open': total_open, 'mode': 'global'},
    )


def _format_routing_response(message: str, area_hint: str = '') -> Tuple[str, Dict[str, object]]:
    pred = get_classifier().predict(message)
    cat_slug = str(pred['category'])
    routing = suggest_routing(category=cat_slug, area=area_hint, address=message)
    if routing.get('matched'):
        return (
            f"Suggested routing for {pred['category_label']} in {routing['city']}:\n"
            f"- Authority: {routing['authority']}\n"
            f"- Department: {routing['department']}\n"
            f"- Source checked ({routing['checked_date']}): {routing['source']}\n"
            "Note: Citizens confirm details and official assignment remains manual.",
            {'matched': True, 'category': cat_slug, 'city': routing['city']},
        )
    return (
        'No verified municipal routing table entry matched that area (currently seeded for Gandhinagar & Ahmedabad only). '
        'Issues are assigned manually by municipal officials.',
        {'matched': False, 'category': cat_slug},
    )


class GroundedCivicAssistant:
    """Grounded, bilingual/multilingual assistant using live DB data + seeded routing."""

    def generate_reply(
        self,
        *,
        user_message: str,
        user=None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        area: str = '',
    ) -> Dict[str, object]:
        start = time.monotonic()
        lang = detect_language(user_message)
        intent = detect_assistant_intent(user_message)
        facts: Dict[str, object] = {'language': lang, 'intent': intent}

        # Optional provider stub (disabled by default; zero paid calls in tests/default)
        provider = get_llm_provider()
        _provider_res = provider.complete(
            system_prompt='Civic assistant grounded helper',
            user_prompt=user_message[:500],
        )

        if intent == 'my_issues':
            reply, extra = _format_my_issues_response(user, lang)
            facts.update(extra)
        elif intent == 'nearby_issues':
            reply, extra = _format_nearby_response(
                message=user_message,
                latitude=latitude,
                longitude=longitude,
                area_hint=area,
            )
            facts.update(extra)
        elif intent == 'sla_lookup':
            reply = _format_sla_summary(lang)
            facts['sla_source'] = 'issues.constants.CANONICAL_CATEGORY_SPECS'
        elif intent == 'routing_lookup':
            reply, extra = _format_routing_response(user_message, area_hint=area)
            facts.update(extra)
        elif intent == 'report_issue':
            if lang == 'hi':
                reply = (
                    'समस्या रिपोर्ट करने के लिए Dashboard > Report Issue (/dashboard/issues/new) पर जाएं:\n'
                    '1. फोटो जोड़ें (EXIF स्वतः हटाया जाएगा)\n'
                    '2. श्रेणी चुनें (सड़क/गड्ढा, कचरा, पानी/नाला, स्ट्रीटलाइट)\n'
                    '3. मैप पर पिन सेट करें और सबमिट करें।'
                )
            elif lang == 'gu':
                reply = (
                    'ફરિયાદ નોંધાવવા Dashboard > Report Issue (/dashboard/issues/new) ખોલો:\n'
                    '1. ફોટો અપલોડ કરો (EXIF ડેટા સુરક્ષા માટે દૂર થાય છે)\n'
                    '2. કેટેગરી પસંદ કરો (રસ્તો/ખાડો, કચરો, પાણી/ગટર, સ્ટ્રીટલાઈટ)\n'
                    '3. નકશા પર પિન મૂકીને સબમિટ કરો.'
                )
            else:
                reply = (
                    'To report an issue, open Dashboard > Report Issue (/dashboard/issues/new):\n'
                    '1. Describe the problem and upload a photo (EXIF location metadata is stripped on upload)\n'
                    '2. Review AI category/duplicate/routing hints (you confirm everything)\n'
                    '3. Confirm the map pin and submit to start the public status timeline.'
                )
        elif intent == 'track_verify':
            if lang == 'hi':
                reply = (
                    'समस्या की स्थिति और सत्यापन के लिए Dashboard > Issues (/dashboard/issues) या Maps पर जाएं। '
                    'वहां आप पड़ोसी समस्या का समर्थन कर सकते हैं, स्थिति इतिहास देख सकते हैं, और समाधान के बाद पहले/बाद की फोटो से सत्यापन कर सकते हैं।'
                )
            elif lang == 'gu':
                reply = (
                    'ફરિયાદની સ્થિતિ જોવા અને ચકાસવા માટે Dashboard > Issues (/dashboard/issues) અથવા Maps ખોલો. '
                    'તમે પડોશીઓની ફરિયાદને સમર્થન આપી શકો છો અને ઉકેલ પછી પહેલાં/પછીના ફોટા ચકાસી શકો છો.'
                )
            else:
                reply = (
                    'Open Dashboard > Issues (/dashboard/issues) or Issue Map (/dashboard/maps) to follow status transitions '
                    '(reported -> assigned -> in_progress -> resolved -> closed/reopened), support nearby issues, and verify before/after proof photos.'
                )
        elif intent == 'account':
            reply = (
                'Open Dashboard > Settings (/dashboard/settings) to update your profile or notification preferences.'
            )
        else:
            reply = (
                "I can help using live platform data with:\n"
                "- Your reported issues count and statuses (ask: 'my issues')\n"
                "- Open issues nearby or SLA targets by category (ask: 'SLA targets' or 'nearby issues')\n"
                "- Gandhinagar / Ahmedabad department lookup (ask: 'which department handles garbage in Gandhinagar?')\n"
                "- Steps to report, support, or verify fixes with before/after photos."
            )

        elapsed_ms = int((time.monotonic() - start) * 1000)
        return {
            'reply': reply,
            'intent': intent,
            'language': lang,
            'response_time_ms': elapsed_ms,
            'model_version': ASSISTANT_MODEL_VERSION,
            'facts': facts,
            'quick_replies': self.get_quick_replies(intent),
        }

    def get_quick_replies(self, intent: str) -> List[Dict[str, str]]:
        quick_map = {
            'my_issues': [
                {'text': 'View My Issues', 'action': 'navigate', 'url': '/dashboard/issues'},
                {'text': 'Report Issue', 'action': 'navigate', 'url': '/dashboard/issues/new'},
            ],
            'nearby_issues': [
                {'text': 'Open Issue Map', 'action': 'navigate', 'url': '/dashboard/maps'},
                {'text': 'Browse Issues', 'action': 'navigate', 'url': '/dashboard/issues'},
            ],
            'sla_lookup': [
                {'text': 'Report Issue', 'action': 'navigate', 'url': '/dashboard/issues/new'},
                {'text': 'Browse Issues', 'action': 'navigate', 'url': '/dashboard/issues'},
            ],
            'routing_lookup': [
                {'text': 'Report Issue', 'action': 'navigate', 'url': '/dashboard/issues/new'},
            ],
            'account': [
                {'text': 'Open Settings', 'action': 'navigate', 'url': '/dashboard/settings'},
            ],
        }
        return quick_map.get(
            intent,
            [
                {'text': 'Report Issue', 'action': 'navigate', 'url': '/dashboard/issues/new'},
                {'text': 'Browse Issues', 'action': 'navigate', 'url': '/dashboard/issues'},
                {'text': 'Issue Map', 'action': 'navigate', 'url': '/dashboard/maps'},
                {'text': 'Settings', 'action': 'navigate', 'url': '/dashboard/settings'},
            ],
        )


_assistant_singleton: Optional[GroundedCivicAssistant] = None


def get_grounded_assistant() -> GroundedCivicAssistant:
    global _assistant_singleton
    if _assistant_singleton is None:
        _assistant_singleton = GroundedCivicAssistant()
    return _assistant_singleton
