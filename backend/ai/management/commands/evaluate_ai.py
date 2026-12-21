from django.core.management.base import BaseCommand

from ai.classifier import get_classifier
from ai.eval import run_full_evaluation, write_evaluation_report


class Command(BaseCommand):
    help = 'Evaluate civic AI classifier and duplicate similarity, writing docs/ai-evaluation.md.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--warmup-only',
            action='store_true',
            help='Only fit and verify the local classifier without overwriting docs/ai-evaluation.md.',
        )

    def handle(self, *args, **options):
        clf = get_classifier()
        self.stdout.write(f'Classifier ready: {clf.model_version}')
        if options.get('warmup_only'):
            return

        results = run_full_evaluation()
        report_path = write_evaluation_report()
        acc = results['classification']['accuracy'] * 100
        self.stdout.write(
            self.style.SUCCESS(
                f"Evaluation complete: {results['classification']['correct']}/{results['classification']['total_eval']} "
                f"({acc:.1f}%) -> {report_path}"
            )
        )
