from django.core.management.base import BaseCommand, CommandError

from ai.classifier import MODEL_VERSION, get_classifier
from ai.eval import run_full_evaluation, write_evaluation_report
from ai.priority import PRIORITY_MODEL_VERSION, get_priority_predictor


class Command(BaseCommand):
    help = 'Evaluate civic AI category, priority, and duplicate models, writing docs/ai-evaluation.md.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--warmup-only',
            action='store_true',
            help='Only fit and verify the ML models (fails build if rules fallback active).',
        )

    def handle(self, *args, **options):
        clf = get_classifier()
        self.stdout.write(f'Classifier ready: {clf.model_version}')
        if not clf.model_version.startswith('tfidf-logreg'):
            raise CommandError(
                f'Expected {MODEL_VERSION} fitted from backend/ai/data/ai_seed_examples.csv, got {clf.model_version}.'
            )

        prio = get_priority_predictor()
        self.stdout.write(f'Priority predictor ready: {prio.model_version}')
        if not prio.model_version.startswith('priority-hybrid'):
            raise CommandError(
                f'Expected {PRIORITY_MODEL_VERSION} fitted from backend/ai/data/priority_seed_examples.csv, got {prio.model_version}.'
            )

        if options.get('warmup_only'):
            return

        results = run_full_evaluation()
        report_path = write_evaluation_report()
        cat_acc = results['classification']['accuracy'] * 100
        prio_acc = results['priority']['accuracy'] * 100
        self.stdout.write(
            self.style.SUCCESS(
                f"Evaluation complete: category {results['classification']['correct']}/{results['classification']['total_eval']} ({cat_acc:.1f}%), "
                f"priority {results['priority']['correct']}/{results['priority']['total_eval']} ({prio_acc:.1f}%) -> {report_path}"
            )
        )
