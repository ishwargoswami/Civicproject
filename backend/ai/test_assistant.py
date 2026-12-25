"""The assistant: does it understand, does it tell the truth, does it remember."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from ai.assistant import ANSWERS, get_grounded_assistant
from ai.assistant_texts import BUTTONS, CATEGORIES, LANGUAGES, QUESTIONS, STATUSES, TEXTS
from ai.intents import SURE_ENOUGH, load_examples, rank_intents
from chatbot.views import contains_legacy_claim
from issues import handovers, services
from issues.constants import CANONICAL_CATEGORY_SPECS, STATUS_CHOICES
from issues.models import Handover, IssueCategory

User = get_user_model()
MANDVI = {'latitude': 22.83, 'longitude': 69.35, 'area': 'Mandvi, Kachchh'}


class UnderstandingTests(SimpleTestCase):
    def test_most_questions_it_never_saw_are_understood(self):
        """Do not copy these questions into the examples: the score would lie."""
        questions = load_examples('chat_eval.csv')
        self.assertFalse(set(questions) & set(load_examples('chat_examples.csv')))
        right = wrong = 0
        for text, intent in questions:
            best, share = rank_intents(text)[0]
            right += best == intent
            wrong += best != intent and share >= SURE_ENOUGH
        self.assertGreaterEqual(right / len(questions), 0.75)
        self.assertLessEqual(wrong / len(questions), 0.15)

    def test_every_example_and_button_has_an_answer(self):
        self.assertEqual({intent for _, intent in load_examples('chat_examples.csv')}, set(ANSWERS))
        for intent, versions in QUESTIONS.items():
            for text in versions:
                with self.subTest(text=text):
                    best, share = rank_intents(text)[0]
                    self.assertEqual(best, intent)
                    self.assertGreaterEqual(share, SURE_ENOUGH)

    def test_every_sentence_exists_in_every_language(self):
        for table in (TEXTS, QUESTIONS, BUTTONS, CATEGORIES, STATUSES):
            for key, versions in table.items():
                with self.subTest(key=key):
                    self.assertEqual(len(versions), len(LANGUAGES))
                    # History hides messages with claims of removed features.
                    self.assertFalse(any(contains_legacy_claim(text) for text in versions))
        self.assertEqual(set(CATEGORIES), set(CANONICAL_CATEGORY_SPECS))
        self.assertEqual(set(STATUSES), {status for status, _ in STATUS_CHOICES})


class ConversationTests(TestCase):
    def setUp(self):
        self.asha = User.objects.create_user(
            username='asha', email='asha@example.test', password='a-test-pass-9', first_name='Asha')
        self.officer = User.objects.create_user(
            username='ravi', email='ravi@example.test', password='a-test-pass-9',
            first_name='Ravi', last_name='Shah', role='official')
        self.garbage = self.report('Garbage near bus stand', 'garbage')
        self.memory = {}

    def report(self, title, category, **changes):
        IssueCategory.objects.get_or_create(
            slug=category, defaults={'name': category, 'is_active': True})
        issue, _ = services.create_issue(
            reported_by=self.asha, category=category, title=title, description=title,
            latitude=22.83, longitude=69.35, area='Mandvi, Kachchh')
        type(issue).objects.filter(pk=issue.pk).update(**changes) if changes else None
        return issue

    def tell(self, message, **who):
        answer = get_grounded_assistant().generate_reply(
            user_message=message, memory=self.memory, **who)
        self.memory = answer['memory']
        return answer

    def test_a_described_problem_leads_to_a_filled_in_form(self):
        words = 'there is garbage outside my house'
        answer = self.tell(words, **MANDVI)
        self.assertEqual((answer['intent'], answer['facts']['category']), ('problem', 'garbage'))
        self.assertEqual(answer['facts']['same_nearby'], 1)
        for button in (answer['quick_replies'][0], self.tell('yes')['quick_replies'][0]):
            self.assertEqual(button['url'], '/dashboard/issues/new?category=garbage')
            self.assertEqual(button['description'], words)

    def test_everyday_problems_are_recognised_in_every_language(self):
        for category, text in (
            ('streetlight', 'બત્તી બંધ છે ત્રણ દિવસથી'),
            ('garbage', 'કચરાની ગાડી આવતી નથી'),
            ('water_drainage', 'ગટર જામ થઈ ગઈ'),
            ('road_pothole', 'रोड बहुत खराब है'),
            ('water_drainage', 'नल में पानी नहीं है'),
            ('garbage', 'kude ka dher laga hai'),
            ('streetlight', 'chauraha par andhera hai'),
            ('water_drainage', 'drainage water is coming on the road'),
            ('garbage', 'nobody picks up the trash here for a week'),
        ):
            with self.subTest(text=text):
                answer = self.tell(text)
                self.assertEqual(
                    (answer['intent'], answer['facts'].get('category')), ('problem', category))

    def test_danger_always_comes_with_a_warning(self):
        for text in ('an electric wire is hanging near the school', 'open manhole on the road',
                     'बिजली का तार लटक रहा है', 'વીજળીનો તાર લટકે છે', 'bijli ka taar gir gaya'):
            with self.subTest(text=text):
                self.assertIn('112', self.tell(text)['reply'])
        self.assertNotIn('112', self.tell('there is garbage outside my house')['reply'])
        self.assertIn('112', self.tell('police number')['reply'])

    def test_a_code_shows_who_has_it_and_that_it_is_late(self):
        handovers.give_to_official(self.garbage, self.officer, recorded_by=None)
        now = timezone.now()
        Handover.objects.update(
            started_at=now - timedelta(days=9), target_at=now - timedelta(days=6, hours=1))
        reply = self.tell(f'where is {self.garbage.tracking_code.lower()}?')['reply']
        for part in ('Garbage near bus stand', 'Ravi Shah', '9 days', 'passed 6 days ago'):
            self.assertIn(part, reply)
        # The next question is about the same report.
        self.assertIn('Ravi Shah', self.tell('how long will it take')['reply'])

    def test_hidden_reports_stay_hidden(self):
        hidden = self.report('Secret title', 'garbage', is_hidden=True)
        answers = [self.tell(text, **MANDVI) for text in (
            hidden.tracking_code, 'problems near me', 'summary of my area')]
        self.assertFalse([a for a in answers if 'Secret title' in f"{a['reply']}{a['quick_replies']}"])

    def test_places_can_be_named_remembered_and_changed(self):
        self.assertIn('Which place', self.tell('problems near me')['reply'])
        self.assertEqual(self.tell('Mandvi')['facts']['nearby_count'], 1)
        self.assertEqual(self.tell('what about in Bhuj')['facts']['nearby_count'], 0)
        self.tell('which department handles garbage')
        self.assertIn('Gandhinagar Municipal', self.tell('and in gandhinagar?')['reply'])

    def test_it_answers_in_the_language_of_the_person(self):
        self.assertEqual(self.tell('રસ્તા પર ખાડો છે')['language'], 'gu')
        self.assertEqual(self.tell(self.garbage.tracking_code)['language'], 'gu')
        self.assertIn('कचरा', self.tell('घर के बाहर कचरा पड़ा है')['reply'])

    def test_it_knows_the_name_of_the_app(self):
        self.assertEqual(self.tell('theek hua?')['intent'], 'my_issues')
        for text in ('what is theek hua', 'who are you'):
            self.assertIn('Theek Hua?', self.tell(text)['reply'])
        # The words on the button must stay the words on the page.
        self.assertIn('Nahi, abhi nahi', self.tell('it says fixed but it is not fixed')['reply'])

    def test_it_admits_when_it_does_not_understand(self):
        answer = self.tell('asdfgh qwerty')
        self.assertEqual(answer['intent'], 'unsure')
        self.assertTrue(all(button['action'] == 'ask' for button in answer['quick_replies']))

    def test_memory_lives_with_the_chat_not_with_the_person_asking(self):
        client = APIClient()
        chat = client.post('/api/chatbot/session/start/', {}, format='json').data['session_id']
        send = lambda text: client.post(
            '/api/chatbot/message/send/', {'session_id': chat, 'message': text}, format='json').data
        send('street light is not working')
        self.assertIn('3 days', send('how many days will it take')['bot_response']['message'])
        self.assertNotIn('memory', send('hi')['bot_response'])
