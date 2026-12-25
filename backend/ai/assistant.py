"""The civic assistant: understands a question, then answers from live data.

intents.py decides what the person wants. The answers are fixed sentences
(assistant_texts.py) filled with facts from the database, so the assistant can
be unhelpful but cannot make things up. No outside service is called.
"""
import re
import time
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone

from issues import handovers
from issues.area import area_filters, suggest_radius
from issues.constants import CANONICAL_CATEGORY_SPECS, SLA_DAYS_BY_CATEGORY
from issues.identity import CODE_ALPHABET
from issues.models import Handover, Issue
from issues.records import ENOUGH_TURNS

from .assistant_texts import (
    BUTTONS, CATEGORIES, LANGUAGES, QUESTIONS, STATUSES, days, say,
)
from .classifier import RULE_KEYWORDS, get_classifier
from .intents import SURE_ENOUGH, rank_intents
from .language import detect_language
from .routing import ROUTING_TABLE, suggest_routing

ASSISTANT_MODEL_VERSION = 'civic-assistant-v2.0'
SHOWN = 3

CODE = re.compile(r'\bCP[\s-]?([A-Z0-9]{8})\b', re.IGNORECASE)
YES = {'yes', 'y', 'ya', 'yeah', 'yep', 'ok', 'okay', 'sure', 'haan', 'han', 'ha', 'ji',
       'please', 'हां', 'हाँ', 'जी', 'ठीक', 'है', 'હા', 'હાં', 'જી', 'ઓકે'}
NO = {'no', 'n', 'nope', 'nahi', 'nahin', 'na', 'not', 'now', 'नहीं', 'ना', 'ના', 'નહીં', 'thanks'}
DANGER = re.compile(
    r'electrocut|electric shock|spark|short.?circuit|gas leak|on fire|caught fire|collaps|'
    r'(live|hanging|loose|exposed|fallen|broken|open|electric)\s+(electric\s+)?wire|'
    r'wire (is |has )?(hanging|fallen|lying|open|broken)|'
    r'(open|uncovered|missing)\s+manhole|manhole (cover )?(is )?(open|missing)|'
    r'current (lag|aa raha|mar)|taar (latak|gir|toot|tut)|aag lag|'
    r'करंट|चिंगारी|तार (लटक|गिर|टूट)|आग लग|खुला मैनहोल|'
    r'કરંટ|તણખા|તાર (લટક|પડ|તૂટ)|આગ લાગ|ખુલ્લું મેનહોલ', re.IGNORECASE)
# Someone who already complained, and not someone describing a new problem.
COMPLAINED = re.compile(
    r'complain|report|officer|shikayat|fariyad|शिकायत|रिपोर्ट|अधिकारी|ફરિયાદ|રિપોર્ટ|અધિકારી', re.IGNORECASE)
EMERGENCY = re.compile(
    r'\bpolice\b|ambulance|fire brigade|emergency|पुलिस|एम्बुलेंस|પોલીસ|એમ્બ્યુલન્સ', re.IGNORECASE)
PLACE = (
    re.compile(r'\b(?:in|near|at|around|of)\s+([a-z][a-z .-]{2,40})', re.IGNORECASE),
    re.compile(r'\b([a-z]{3,30})\s+(?:mein|me|ma|ke paas|ni aaspas)\b', re.IGNORECASE),  # Hinglish
    re.compile(r'([\u0900-\u097f]{3,30})\s+(?:में|के पास)'),
    re.compile(r'([\u0a80-\u0aff]{3,30}?)(?:માં|\s+પાસે|ની આસપાસ)'),
)
# "And in Gandhinagar?" asks the last question again.
AGAIN = re.compile(
    r'^\s*(and\b|what about|how about|aur\b|ane\b|और\s|અને\s)', re.IGNORECASE)
# Words that follow "in" or "near" without naming a place.
NOT_PLACES = {
    'me', 'my', 'mine', 'our', 'us', 'here', 'the', 'this', 'that', 'a', 'an', 'area', 'city',
    'town', 'village', 'home', 'house', 'street', 'road', 'ward', 'mere', 'mera', 'hamare',
    'near', 'around', 'about', 'app', 'website', 'report', 'issue', 'issues', 'complaint', 'progress', 'time', 'general',
    'days', 'week', 'month', 'today', 'baare', 'gaon', 'sheher', 'ilake', 'india',
    'मेरे', 'इलाके', 'शहर', 'गांव', 'आस', 'बारे', 'होने', 'વિસ્તાર', 'મારા', 'ગામ', 'શહેર',
}


def _words(message):
    return [word for word in re.split(r'[\s,.!?;:"\'()।]+', message.lower()) if word]


def _button(key, lang, url):
    return {'text': BUTTONS[key][LANGUAGES.index(lang)], 'action': 'navigate', 'url': url}


def _ask(intent, lang):
    return {'text': QUESTIONS[intent][LANGUAGES.index(lang)], 'action': 'ask'}


def _category_name(slug, lang):
    return CATEGORIES[slug][LANGUAGES.index(lang)]


def _status_name(status, lang):
    return STATUSES[status][LANGUAGES.index(lang)]


def _since(moment):
    return max(0, (timezone.now() - moment).days)


def _issue_button(issue):
    title = issue.title if len(issue.title) <= 34 else f'{issue.title[:33]}…'
    return {'text': title, 'action': 'navigate', 'url': f'/dashboard/issues/{issue.pk}'}


def category_in(message):
    """The kind of problem named in the message, or None."""
    words = set(_words(message))
    lowered = message.lower()
    hits = {
        slug: sum(
            keyword in words or f'{keyword}s' in words if keyword.isascii() and ' ' not in keyword
            else keyword in lowered
            for keyword in keywords
        )
        for slug, keywords in RULE_KEYWORDS.items()
    }
    # Water "on the road" is about the water, and a smelling drain about the drain.
    if hits['water_drainage']:
        hits['water_drainage'] += 0.5
    best = max(hits, key=hits.get)
    tied = list(hits.values()).count(hits[best]) > 1
    return best if hits[best] and not tied else None


def _described_category(message):
    """Like category_in, but also guesses from a longer description."""
    found = category_in(message)
    if found:
        return found
    guess = get_classifier().predict(message)
    return None if guess['low_confidence'] or not guess['reasons'] else guess['category']


class Conversation:
    """One message, with what is known about the person and the talk so far.

    ``memory`` is kept with the chat session: the language, the last issue,
    the last kind of problem, and what a plain "yes" would mean.
    """

    def __init__(self, message, *, user, point, area_name, memory):
        self.message = message
        self.user = user if user and user.is_authenticated else None
        self.point = point
        self.area_name = area_name.strip()
        self.memory = memory
        self.offer = memory.pop('offer', None)
        self.facts = {}
        self.buttons = []
        self.lang = self._language()
        memory['language'] = self.lang

    def _language(self):
        found = detect_language(self.message)
        # "ok" or a bare code says nothing about the language: keep the last one.
        has_text = len(_words(CODE.sub('', self.message))) > 1 or found != 'en'
        return found if has_text else self.memory.get('language', found)

    def say(self, key, **values):
        return say(key, self.lang, **values)

    def button(self, key, url):
        self.buttons.append(_button(key, self.lang, url))

    def ask(self, *intents):
        self.buttons += [_ask(intent, self.lang) for intent in intents]

    def days(self, count):
        return days(count, self.lang)

    def count(self, number, word):
        if self.lang != 'en':
            return str(number)
        return f'{number} {word}' if number == 1 else f'{number} {word}s'

    # --- Which place, which kind of problem ---------------------------------

    def category(self):
        """Named now, or talked about just before."""
        found = category_in(self.message)
        if found:
            self.memory['category'] = found
        return found or self.memory.get('category')

    def named_place(self):
        lowered = self.message.lower()
        known = [
            name for city in ROUTING_TABLE.values() for name in city['area_keywords']
            if re.search(rf'\b{re.escape(name)}\b', lowered)
        ]
        if known:
            return max(known, key=len).title()
        for pattern in PLACE:
            for match in pattern.finditer(self.message):
                words = [word for word in match.group(1).split()
                         if word.lower().strip('.-') not in NOT_PLACES]
                if words and len(words) == len(match.group(1).split()):
                    return ' '.join(words)[:40]
        return ''

    def around(self):
        """``(issues, name)`` for the place asked about, or ``(None, '')``."""
        visible = Issue.objects.visible()
        name = self.named_place()
        if name:
            return visible.filter(Q(area__icontains=name) | Q(address__icontains=name)), name
        if self.point:
            radius = suggest_radius(visible, *self.point)['radius']
            name = self.area_name or say('my_area', self.lang)
            return visible.filter(**area_filters((*self.point, radius))), name
        return None, ''


# --- Answers. Each returns text and may add buttons, facts and memory. -------

def greeting(chat):
    name = f' {chat.user.first_name}' if chat.user and chat.user.first_name else ''
    chat.button('report', '/dashboard/issues/new')
    chat.ask('nearby_issues', 'my_issues', 'how_it_works')
    return chat.say('greeting', name=name)


def thanks(chat):
    return chat.say('thanks')


def about(chat):
    chat.button('report', '/dashboard/issues/new')
    chat.ask('nearby_issues', 'my_issues', 'no_response')
    return chat.say('about', app=settings.APP_NAME)


def report_issue(chat):
    chat.button('report', '/dashboard/issues/new')
    chat.ask('privacy', 'how_it_works')
    return chat.say('report_issue')


def _report_button(chat, category, description):
    button = _button('report_this', chat.lang, f'/dashboard/issues/new?category={category}')
    chat.buttons.append({**button, 'description': description})


def _choose_category(chat):
    chat.buttons += [
        {'text': _category_name(slug, chat.lang), 'action': 'ask'} for slug in CATEGORIES
    ]


def problem(chat):
    category = _described_category(chat.message)
    chat.facts['category'] = category
    chat.memory['problem'] = chat.message[:500]
    warning = f"{chat.say('danger')}\n" if DANGER.search(chat.message) else ''
    chat.facts['danger'] = bool(warning)
    if category is None:
        chat.memory['offer'] = 'category'
        _choose_category(chat)
        return warning + chat.say('problem_unclear')
    return warning + _offer_report(chat, category)


def _offer_report(chat, category):
    chat.memory.update(category=category, offer='report')
    lines = [chat.say(
        'problem', category=_category_name(category, chat.lang),
        days=chat.days(SLA_DAYS_BY_CATEGORY[category]),
    )]
    _report_button(chat, category, chat.memory.get('problem', ''))
    issues, place = chat.around()
    if issues is not None:
        same = issues.open().filter(category__slug=category)
        count = same.count()
        chat.facts['same_nearby'] = count
        if count:
            lines.append(chat.say('problem_nearby', place=place, count=count))
            chat.buttons += [
                _issue_button(issue) for issue in same.order_by('-supporter_count', 'created_at')[:SHOWN]
            ]
    lines.append(chat.say('problem_next'))
    return '\n'.join(lines)


def issue_status(chat, issue, *, short=False):
    """Where one report stands, in the words of the chain itself."""
    chat.memory['issue'] = str(issue.pk)
    chat.memory['category'] = issue.category.slug
    lines = [chat.say(
        'issue_status', title=issue.title[:80], code=issue.tracking_code,
        status=_status_name(issue.status, chat.lang), days=chat.days(_since(issue.created_at)),
    )]
    chat.buttons.append(_issue_button(issue))
    if not issue.is_open:
        if issue.status == 'resolved':
            lines.append(chat.say('check_repair'))
        return '\n'.join(lines)

    step = handovers.current_step(issue)
    if step is None:
        lines.append(chat.say('holder_none'))
        return '\n'.join(lines)
    key = 'holder' if step.source == 'app' else 'holder_told'
    lines.append(chat.say(key, holder=step.holder_name, days=chat.days(_since(step.started_at))))
    if step.target_at:
        left = step.target_at - timezone.now()
        late = left < timedelta(0)
        lines.append(chat.say(
            'target_late' if late else 'target_left', days=chat.days(abs(left).days)
        ))
    if short:
        return '\n'.join(lines)
    if step.expected_on:
        lines.append(chat.say(
            'delay', date=f'{step.expected_on:%d-%m-%Y}', reason=step.delay_reason
        ))
    place = step.organization_id and handovers.queue_position(issue, step.organization_id)
    if place:
        lines.append(chat.say('queue', **place))
    return '\n'.join(lines)


def by_code(chat, code):
    code = f'CP-{code.upper()}'
    issue = Issue.objects.visible().select_related('category').filter(tracking_code=code).first()
    chat.facts['found'] = issue is not None
    if issue is None:
        chat.button('track', '/dashboard/track')
        return chat.say('code_unknown', code=code)
    text = issue_status(chat, issue)
    chat.ask('no_response', 'verify_fix')
    return text


def my_issues(chat):
    if chat.user is None:
        chat.facts['authenticated'] = False
        chat.button('track', '/dashboard/track')
        chat.button('sign_in', '/login')
        return chat.say('my_issues_guest')
    mine = Issue.objects.filter(reported_by=chat.user).select_related('category')
    category = category_in(chat.message)
    if category and mine.filter(category__slug=category).exists():
        mine = mine.filter(category__slug=category)
    counts = dict(mine.values_list('status').annotate(Count('pk')).order_by('status'))
    total = sum(counts.values())
    chat.facts.update(authenticated=True, total=total, by_status=counts)
    if not total:
        chat.button('report', '/dashboard/issues/new')
        return chat.say('my_issues_none')
    breakdown = ', '.join(
        f'{_status_name(status, chat.lang)}: {number}' for status, number in counts.items()
    )
    latest = [issue_status(chat, issue, short=True) for issue in mine.order_by('-created_at')[:SHOWN]]
    if len(latest) > 1:
        chat.memory.pop('issue', None)
    chat.button('my_page', '/dashboard/citizen')
    return '\n'.join([
        chat.say('my_issues', total=chat.count(total, 'issue'), breakdown=breakdown), *latest,
    ])


def track_code(chat):
    chat.button('track', '/dashboard/track')
    chat.ask('my_issues')
    return chat.say('track_code')


def nearby_issues(chat):
    issues, place = chat.around()
    if issues is None:
        chat.memory['offer'] = 'nearby_issues'
        chat.button('choose_area', '/dashboard/issues')
        return chat.say('which_place')
    found = issues.open().select_related('category')
    category = category_in(chat.message)
    if category:
        found = found.filter(category__slug=category)
    count = found.count()
    chat.facts['nearby_count'] = count
    if not count:
        chat.button('report', '/dashboard/issues/new')
        chat.button('map', '/dashboard/maps')
        return chat.say('nearby_none', place=place)
    lines = [chat.say('nearby', place=place, count=chat.count(count, 'problem'))]
    for issue in found.order_by('-supporter_count', 'created_at')[:SHOWN]:
        waiting = chat.days(_since(issue.created_at))
        lines.append(f'- {issue.title[:60]} ({_category_name(issue.category.slug, chat.lang)}, {waiting})')
        chat.buttons.append(_issue_button(issue))
    chat.button('browse', '/dashboard/issues')
    chat.ask('area_summary')
    return '\n'.join(lines)


def area_summary(chat):
    issues, place = chat.around()
    if issues is None:
        issues, place = Issue.objects.visible(), chat.say('india')
        chat.button('choose_area', '/dashboard/issues')
    waiting = issues.open()
    numbers = issues.aggregate(
        fresh=Count('pk', filter=Q(created_at__gte=timezone.now() - timedelta(days=30))),
    )
    numbers.update(
        open=waiting.count(),
        confirmed=issues.filter(
            status='closed', verifications__actually_fixed=True
        ).distinct().count(),
    )
    chat.facts.update(numbers)
    lines = [chat.say('summary', place=place, **numbers)]
    top = waiting.values('category__slug').annotate(count=Count('pk')).order_by('-count').first()
    oldest = waiting.order_by('created_at').first()
    if top and top['category__slug'] in CATEGORIES:
        lines.append(chat.say(
            'summary_top', category=_category_name(top['category__slug'], chat.lang),
            count=top['count'],
        ))
    if oldest:
        lines.append(chat.say(
            'summary_oldest', title=oldest.title[:60], code=oldest.tracking_code,
            days=chat.days(_since(oldest.created_at)),
        ))
        chat.buttons.append(_issue_button(oldest))
    chat.buttons.append({**_button('share', chat.lang, ''), 'action': 'share'})
    return '\n'.join(lines)


def sla_lookup(chat):
    named = category_in(chat.message)
    issue = None if named else _remembered_issue(chat)
    status = f'{issue_status(chat, issue)}\n' if issue else ''
    category = chat.category()
    if category:
        return status + chat.say(
            'time_one', category=_category_name(category, chat.lang),
            days=chat.days(SLA_DAYS_BY_CATEGORY[category]),
        )
    lines = '\n'.join(
        f"- {_category_name(slug, chat.lang)}: {chat.days(spec['sla_days'])}"
        for slug, spec in CANONICAL_CATEGORY_SPECS.items()
    )
    return chat.say('time_all', lines=lines)


def _remembered_issue(chat):
    if not chat.memory.get('issue'):
        return None
    return Issue.objects.visible().select_related('category').filter(
        pk=chat.memory['issue']
    ).first()


def routing_lookup(chat):
    category = chat.category()
    if category is None:
        chat.memory['offer'] = 'routing_lookup'
        _choose_category(chat)
        return chat.say('routing_which')
    route = suggest_routing(category=category, area=chat.named_place() or chat.area_name)
    chat.facts.update(category=category, matched=route['matched'])
    chat.button('report', f'/dashboard/issues/new?category={category}')
    if not route['matched']:
        return chat.say('routing_unknown')
    return chat.say(
        'routing', category=_category_name(category, chat.lang), city=route['city'],
        department=route['department'], authority=route['authority'],
        source=route['source'], checked=route['checked_date'],
    )


def no_response(chat):
    issue = _remembered_issue(chat)
    status = f'{issue_status(chat, issue, short=True)}\n' if issue else ''
    if not issue:
        chat.ask('my_issues')
    chat.ask('records')
    return status + chat.say('no_response')


def verify_fix(chat):
    issue = _remembered_issue(chat)
    if issue:
        chat.buttons.append(_issue_button(issue))
    chat.ask('my_issues')
    return chat.say('verify_fix')


def support_issue(chat):
    chat.button('browse', '/dashboard/issues')
    chat.ask('nearby_issues')
    return chat.say('support_issue')


def how_it_works(chat):
    chat.button('report', '/dashboard/issues/new')
    chat.ask('sla_lookup', 'no_response')
    return chat.say('how_it_works')


def records(chat):
    issues, place = chat.around()
    turns = Handover.objects.filter(source='app', ended_at=None, issue__is_hidden=False)
    if issues is not None:
        turns = turns.filter(issue__in=issues)
    numbers = turns.aggregate(
        waiting=Count('pk'), late=Count('pk', filter=handovers.overdue())
    )
    chat.facts.update(numbers)
    chat.button('records', '/dashboard/records')
    return chat.say('records', place=place or chat.say('india'), enough=ENOUGH_TURNS, **numbers)


def privacy(chat):
    chat.button('privacy', '/privacy')
    chat.button('report', '/dashboard/issues/new')
    return chat.say('privacy')


def account(chat):
    if chat.user:
        chat.button('settings', '/dashboard/settings')
    else:
        chat.button('sign_in', '/login')
        chat.button('sign_up', '/register')
        chat.button('reset', '/forgot-password')
    return chat.say('account')


def officials(chat):
    if chat.user is None:
        chat.button('sign_up', '/register')
    chat.button('join', '/join')
    chat.ask('how_it_works')
    return chat.say('officials')


def off_topic(chat):
    chat.button('report', '/dashboard/issues/new')
    chat.ask('nearby_issues', 'how_it_works')
    return chat.say('off_topic')


# Answers that change with the place or the kind of problem.
REPEATABLE = ('nearby_issues', 'area_summary', 'routing_lookup', 'records', 'sla_lookup')

ANSWERS = {
    answer.__name__: answer for answer in (
        greeting, thanks, about, report_issue, problem, my_issues, track_code, nearby_issues,
        area_summary, sla_lookup, routing_lookup, no_response, verify_fix, support_issue,
        how_it_works, records, privacy, account, officials, off_topic,
    )
}


def _follow_up(chat):
    """Replies that only make sense after the last answer: yes, no, a kind, a place."""
    words = set(_words(chat.message))
    category = category_in(chat.message)
    if chat.offer == 'report' and words and words <= YES:
        _report_button(chat, chat.memory['category'], chat.memory.get('problem', ''))
        return 'report_issue', chat.say('form_ready')
    if chat.offer and words and words <= NO:
        chat.ask('nearby_issues', 'my_issues')
        return 'thanks', chat.say('no_thanks')
    last = chat.memory.get('last')
    if last in REPEATABLE and AGAIN.search(chat.message) and (category or chat.named_place()):
        return last, ANSWERS[last](chat)
    if category and len(words) <= 4:
        if chat.offer == 'category':
            return 'problem', _offer_report(chat, category)
        if chat.offer == 'routing_lookup':
            return 'routing_lookup', routing_lookup(chat)
    if chat.offer == 'nearby_issues' and len(words) <= 4 and not words & NOT_PLACES:
        chat.message = f'near {chat.message}' if chat.message.isascii() else chat.message
        return 'nearby_issues', nearby_issues(chat)
    return None


def _understand(chat):
    code = CODE.search(chat.message)
    if code and set(code.group(1).upper()) <= set(CODE_ALPHABET):
        return 'track_code', by_code(chat, code.group(1))
    if code:
        return 'track_code', chat.say('code_unknown', code=code.group(0).upper())
    follow_up = _follow_up(chat)
    if follow_up:
        return follow_up
    if DANGER.search(chat.message):
        return 'problem', problem(chat)
    if EMERGENCY.search(chat.message) and category_in(chat.message) is None:
        return 'emergency', chat.say('emergency')

    ranked = rank_intents(chat.message)
    intent, chance = ranked[0]
    # "No water comes" and "kachra": a named subject is a problem being described.
    is_open_question = chance < SURE_ENOUGH or (
        intent == 'no_response' and not COMPLAINED.search(chat.message)
    )
    if is_open_question and category_in(chat.message):
        return 'problem', problem(chat)
    if chance < SURE_ENOUGH:
        likely = [name for name, share in ranked if name in QUESTIONS and share > SURE_ENOUGH / 2]
        chat.ask(*(likely[:SHOWN] or ('report_issue', 'nearby_issues', 'my_issues')))
        return 'unsure', chat.say('unsure')
    reply = ANSWERS[intent](chat)
    second = ranked[1][0]
    if chance < 0.5 and second in QUESTIONS:
        chat.ask(second)
    return intent, reply


class GroundedCivicAssistant:
    def generate_reply(self, *, user_message, user=None, latitude=None, longitude=None,
                       area='', memory=None):
        started = time.monotonic()
        located = latitude is not None and longitude is not None and (latitude or longitude)
        chat = Conversation(
            user_message, user=user, area_name=area, memory=dict(memory or {}),
            point=(latitude, longitude) if located else None,
        )
        intent, reply = _understand(chat)
        chat.memory['last'] = intent
        return {
            'reply': reply,
            'intent': intent,
            'language': chat.lang,
            'response_time_ms': int((time.monotonic() - started) * 1000),
            'model_version': ASSISTANT_MODEL_VERSION,
            'facts': {'language': chat.lang, 'intent': intent, **chat.facts},
            'quick_replies': _without_repeats(chat.buttons),
            'memory': chat.memory,
        }

    def welcome(self, user=None):
        chat = Conversation('', user=user, point=None, area_name='', memory={})
        return greeting(chat), chat.buttons


def _without_repeats(buttons):
    return list({(button['text'], button.get('url')): button for button in buttons}.values())


_assistant = GroundedCivicAssistant()


def get_grounded_assistant():
    return _assistant
