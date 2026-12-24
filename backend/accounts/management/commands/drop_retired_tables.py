from django.core.management.base import BaseCommand
from django.db import connection, transaction

# Tables of features removed from the code, children before parents.
RETIRED_TABLES = [
    # rewards
    'user_achievements', 'achievements', 'civic_activities', 'community_credits',
    'user_civic_profiles', 'civic_levels',
    # events
    'event_updates', 'event_feedback', 'event_volunteers', 'event_rsvps',
    'event_images', 'events', 'event_categories',
    # forum
    'forum_comment_votes', 'forum_comments', 'petition_signatures', 'petitions',
    'poll_votes', 'poll_options', 'polls', 'forum_post_votes', 'forum_posts',
    'forum_categories',
    # transparency
    'public_documents', 'performance_metrics', 'project_milestones', 'public_projects',
    'public_spending', 'budget_categories', 'departments',
]


class Command(BaseCommand):
    help = (
        'List the tables left behind by removed features (rewards, events, forum, '
        'transparency). With --delete, drop them permanently. While they exist, '
        'PostgreSQL refuses to delete accounts that still have rows in them.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--delete', action='store_true', help='Permanent. Back up first.')

    def handle(self, *args, delete, **options):
        existing = set(connection.introspection.table_names())
        found = [table for table in RETIRED_TABLES if table in existing]
        quote = connection.ops.quote_name
        with transaction.atomic(), connection.cursor() as cursor:
            for table in found:
                cursor.execute(f'SELECT COUNT(*) FROM {quote(table)}')
                rows = cursor.fetchone()[0]
                if delete:
                    cursor.execute(f'DROP TABLE {quote(table)}')
                self.stdout.write(f'{"dropped" if delete else "found"} {table} ({rows} rows)')
        if not found:
            self.stdout.write('No retired tables.')
        elif not delete:
            self.stdout.write('Nothing was changed. Use --delete to remove them.')
