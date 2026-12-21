"""
Management command to set up common chatbot questions
"""
from django.core.management.base import BaseCommand
from chatbot.models import CommonQuestion


class Command(BaseCommand):
    help = 'Set up common chatbot questions (FAQ)'

    def handle(self, *args, **kwargs):
        self.stdout.write('Setting up chatbot FAQ...')
        self.create_common_questions()
        self.stdout.write(self.style.SUCCESS('[SUCCESS] Chatbot FAQ set up successfully!'))

    def create_common_questions(self):
        """Create common questions"""
        questions_data = [
            # General
            {
                'category': 'general',
                'question': 'What is this platform about?',
                'answer': 'This platform lets residents report local civic problems with a photo, rally neighbours in support, track status updates, and verify fixes with before-and-after proof.',
                'keywords': ['about', 'platform', 'what is', 'purpose'],
                'priority': 100,
            },
            {
                'category': 'general',
                'question': 'How do I get started?',
                'answer': 'Create an account or sign in, then: 1) Report an issue with a photo and location, 2) Support nearby issues, 3) Follow the status timeline, and 4) Confirm or reopen after-fix photos.',
                'keywords': ['start', 'begin', 'getting started', 'new'],
                'priority': 90,
            },

            # Issue Reporting
            {
                'category': 'issues',
                'question': 'How do I report a community issue?',
                'answer': 'Go to Dashboard → Report Issue, choose a category (Road & Pothole, Garbage, Water & Drainage, or Streetlight), upload a photo, set the location, and submit.',
                'keywords': ['report', 'issue', 'problem', 'submit'],
                'priority': 100,
            },
            {
                'category': 'issues',
                'question': 'What types of issues can I report?',
                'answer': 'You can report issues in four core categories: Road & Pothole, Garbage, Water & Drainage, and Streetlight.',
                'keywords': ['types', 'categories', 'what can', 'kinds'],
                'priority': 80,
            },
            {
                'category': 'issues',
                'question': 'How can I track my issue?',
                'answer': 'Open any issue from Dashboard → Issues to follow its status timeline (reported, assigned, in progress, resolved, reopened, or closed) and check before-and-after photos.',
                'keywords': ['how long', 'time', 'duration', 'when', 'track', 'status'],
                'priority': 70,
            },

            # Account
            {
                'category': 'account',
                'question': 'How do I update my profile and notifications?',
                'answer': 'Go to Dashboard → Settings to update your personal profile details or configure email, WhatsApp, and push notification preferences.',
                'keywords': ['profile', 'update', 'edit', 'settings', 'notifications'],
                'priority': 75,
            },
        ]
        
        for q_data in questions_data:
            question, created = CommonQuestion.objects.get_or_create(
                question=q_data['question'],
                defaults=q_data
            )
            if created:
                self.stdout.write(f'  [+] Created "{question.question[:50]}"')
            else:
                # Update existing
                for key, value in q_data.items():
                    setattr(question, key, value)
                question.save()
                self.stdout.write(f'  [~] Updated "{question.question[:50]}"')
        
        self.stdout.write(f'\nTotal FAQ: {CommonQuestion.objects.count()}')

