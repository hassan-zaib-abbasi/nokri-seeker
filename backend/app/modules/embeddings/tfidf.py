import math
import re
from collections import Counter

TOKEN = re.compile(r"[a-z0-9][a-z0-9+#.]*[a-z0-9+#]|[a-z0-9]")
STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "was",
        "were",
        "will",
        "with",
        "you",
        "your",
        "we",
        "our",
        "they",
        "their",
        "i",
        "me",
        "my",
        "not",
        "but",
        "if",
        "then",
        "than",
        "so",
        "such",
        "can",
        "",
    ]
)


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOPWORDS]


def _vector(tokens: list[str], idf: dict[str, float]) -> dict[str, float]:
    counts = Counter(tokens)
    vector = {term: (1 + math.log(count)) * idf.get(term, 0.0) for term, count in counts.items()}
    norm = math.sqrt(sum(v * v for v in vector.values())) or 1.0
    return {term: v / norm for term, v in vector.items()}


def tfidf_similarities(query: str, documents: list[str]) -> list[float]:
    """Cosine similarity of the query to each document, with IDF computed over this small corpus."""
    if not documents:
        return []
    doc_tokens = [tokenize(doc) for doc in documents]
    query_tokens = tokenize(query)
    corpus = [*doc_tokens, query_tokens]
    frequency = Counter(term for tokens in corpus for term in set(tokens))
    total = len(corpus)
    idf = {term: math.log((1 + total) / (1 + df)) + 1 for term, df in frequency.items()}
    query_vector = _vector(query_tokens, idf)
    scores = []
    for tokens in doc_tokens:
        doc_vector = _vector(tokens, idf)
        scores.append(
            sum(weight * doc_vector.get(term, 0.0) for term, weight in query_vector.items())
        )
    return scores
