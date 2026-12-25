"""What does this chat message want? A small local model, trained at start-up.

It learns from example questions in data/chat_examples.csv. To teach the
assistant a new way of asking, add a line there and run the ai tests.
"""
import csv
import math
import re
from functools import lru_cache
from pathlib import Path

from .classifier import RULE_KEYWORDS

DATA = Path(__file__).resolve().parent / 'data'
# Below this the assistant asks what was meant instead of guessing.
SURE_ENOUGH = 0.35


SUBJECTS = {word for words in RULE_KEYWORDS.values() for word in words}
WORD = re.compile(r'[^\s,.!?;:"\'()\[\]/।]+')


def _plain(text):
    """Hide what the question is about, so only the way of asking is left.

    "Who fixes lights" and "who cleans drains" then teach the same thing.
    """
    def simplify(match):
        word = match.group(0)
        if word in SUBJECTS or word.rstrip('s') in SUBJECTS:
            return 'xsubjectx'
        return 'xnumberx' if word.isdigit() else word
    return WORD.sub(simplify, text.lower())


def load_examples(name):
    with (DATA / name).open(encoding='utf-8') as file:
        return [(row['text'], row['intent']) for row in csv.DictReader(file)]


@lru_cache(maxsize=1)
def get_model():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import make_pipeline, make_union
    from sklearn.svm import LinearSVC

    texts, intents = zip(*load_examples('chat_examples.csv'))
    words = TfidfVectorizer(
        ngram_range=(1, 2), sublinear_tf=True, token_pattern=WORD.pattern
    )
    # Short pieces of words survive typing mistakes and different spellings.
    pieces = TfidfVectorizer(analyzer='char_wb', ngram_range=(2, 4), sublinear_tf=True)
    model = make_pipeline(
        make_union(words, pieces), LinearSVC(C=0.7, class_weight='balanced', random_state=0)
    )
    return model.fit([_plain(text) for text in texts], intents)


def rank_intents(message):
    """Every intent with its share of the evidence (0 to 1), most likely first."""
    model = get_model()
    # Long messages are mostly story; the model learned from short questions.
    scores = [math.exp(4 * score) for score in model.decision_function([_plain(message[:400])])[0]]
    chances = [score / sum(scores) for score in scores]
    ranked = sorted(zip(model.classes_, chances), key=lambda pair: -pair[1])
    return [(str(intent), float(chance)) for intent, chance in ranked]
