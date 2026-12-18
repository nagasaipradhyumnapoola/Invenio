"""
Lightweight pure-Python NLP & TTL caching utilities.

Replaces heavy C-extension dependencies (scikit-learn / numpy) inside the
serverless FastAPI backend so Vercel deployments stay small and cold-start fast.
"""

import math
import re
import time
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple


_STOPWORDS = frozenset({
    "a", "about", "above", "after", "again", "against", "all", "also", "am", "an",
    "and", "any", "are", "as", "at", "be", "because", "been", "before", "being",
    "below", "between", "both", "but", "by", "can", "could", "did", "do", "does",
    "doing", "down", "during", "each", "few", "for", "from", "further", "had",
    "has", "have", "having", "he", "her", "here", "hers", "herself", "him",
    "himself", "his", "how", "i", "if", "in", "into", "is", "it", "its", "itself",
    "just", "may", "me", "might", "more", "most", "must", "my", "myself", "no",
    "nor", "not", "now", "of", "off", "on", "once", "only", "or", "other", "our",
    "ours", "ourselves", "out", "over", "own", "same", "she", "should", "so",
    "some", "such", "than", "that", "the", "their", "theirs", "them", "themselves",
    "then", "there", "these", "they", "this", "those", "through", "to", "too",
    "under", "until", "up", "upon", "use", "used", "using", "very", "was", "we",
    "were", "what", "when", "where", "which", "while", "who", "whom", "why",
    "will", "with", "within", "without", "would", "you", "your", "yours",
    "paper", "study", "results", "result", "show", "shows", "shown", "based",
    "approach", "method", "methods", "model", "models", "data", "new", "novel",
    "propose", "proposed", "present", "presented", "however", "thus", "therefore",
    "well", "two", "one", "three", "first", "second", "many", "much", "high",
    "low", "large", "small", "different", "various", "several", "including",
    "across", "work", "research", "analysis", "system", "systems", "problem",
})


class TTLCache:
    """Simple bounded in-memory TTL cache to reduce external API 429s."""

    def __init__(self, ttl_seconds: float = 900.0, max_size: int = 512):
        self.ttl = ttl_seconds
        self.max_size = max_size
        self._store: Dict[str, Tuple[float, Any]] = {}

    def get(self, key: str) -> Optional[Any]:
        entry = self._store.get(key)
        if not entry:
            return None
        ts, val = entry
        if time.time() - ts > self.ttl:
            self._store.pop(key, None)
            return None
        return val

    def set(self, key: str, value: Any) -> None:
        if len(self._store) >= self.max_size:
            oldest_key = min(self._store, key=lambda k: self._store[k][0])
            self._store.pop(oldest_key, None)
        self._store[key] = (time.time(), value)


def tokenize(text: str, extra_stop: Optional[set[str]] = None) -> List[str]:
    if not text:
        return []
    raw = re.findall(r"[a-zA-Z][a-zA-Z\-]{2,}", text.lower())
    out: List[str] = []
    for tok in raw:
        clean = tok.strip("-")
        if len(clean) < 3 or clean in _STOPWORDS:
            continue
        if extra_stop and clean in extra_stop:
            continue
        out.append(clean)
    return out


def compute_tfidf_vectors(
    docs: List[str],
    extra_stop: Optional[set[str]] = None,
    use_bigrams: bool = True,
    max_features: int = 1200,
) -> List[Dict[str, float]]:
    """Build L2-normalized sparse TF-IDF vectors (sublinear TF) in pure Python."""
    if not docs:
        return []

    doc_tokens: List[List[str]] = []
    df: Counter[str] = Counter()
    for doc in docs:
        toks = tokenize(doc, extra_stop=extra_stop)
        feats = list(toks)
        if use_bigrams and len(toks) >= 2:
            feats.extend(f"{toks[i]} {toks[i + 1]}" for i in range(len(toks) - 1))
        doc_tokens.append(feats)
        for term in set(feats):
            df[term] += 1

    n_docs = len(docs)
    # Keep top terms by document frequency (filtering singletons if corpus is large enough)
    min_df = 2 if n_docs >= 12 else 1
    candidates = [(term, count) for term, count in df.items() if count >= min_df]
    if not candidates:
        candidates = list(df.items())
    candidates.sort(key=lambda x: (-x[1], x[0]))
    vocab = {term for term, _ in candidates[:max_features]}

    idf = {
        term: math.log((n_docs + 1.0) / (count + 1.0)) + 1.0
        for term, count in df.items()
        if term in vocab
    }

    vectors: List[Dict[str, float]] = []
    for feats in doc_tokens:
        tf = Counter(t for t in feats if t in vocab)
        vec = {term: (1.0 + math.log(count)) * idf[term] for term, count in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values()))
        if norm > 0:
            vec = {k: v / norm for k, v in vec.items()}
        vectors.append(vec)
    return vectors


def sparse_cosine(v1: Dict[str, float], v2: Dict[str, float]) -> float:
    if not v1 or not v2:
        return 0.0
    if len(v1) > len(v2):
        v1, v2 = v2, v1
    return float(sum(val * v2[k] for k, val in v1.items() if k in v2))


def top_terms_from_vectors(vectors: List[Dict[str, float]], top_k: int = 10) -> List[str]:
    if not vectors:
        return []
    totals: Counter[str] = Counter()
    for vec in vectors:
        for term, val in vec.items():
            totals[term] += val
    return [t for t, _ in totals.most_common(top_k)]


def shared_top_terms(v1: Dict[str, float], v2: Dict[str, float], top_k: int = 4) -> List[str]:
    common = {k: min(val, v2[k]) for k, val in v1.items() if k in v2}
    return [t for t, _ in sorted(common.items(), key=lambda x: x[1], reverse=True)[:top_k]]


def simple_cluster_docs(
    vectors: List[Dict[str, float]],
    k: int = 3,
    max_iters: int = 8,
) -> Tuple[List[int], List[List[str]]]:
    """
    Lightweight deterministic spherical k-means over sparse TF-IDF vectors.
    Returns (cluster_assignment_per_doc, top_terms_per_cluster).
    """
    n = len(vectors)
    if n == 0:
        return [], []
    k = max(1, min(k, n))
    if k == 1:
        return [0] * n, [top_terms_from_vectors(vectors, 4)]

    # Deterministic spread initialization (evenly spaced indices)
    step = max(1, n // k)
    centroids: List[Dict[str, float]] = [dict(vectors[min(i * step, n - 1)]) for i in range(k)]
    labels = [0] * n

    for _ in range(max_iters):
        changed = False
        for i, vec in enumerate(vectors):
            best_c = max(range(k), key=lambda c: sparse_cosine(vec, centroids[c]))
            if best_c != labels[i]:
                labels[i] = best_c
                changed = True
        if not changed:
            break
        # Recompute normalized centroids
        new_centroids: List[Dict[str, float]] = []
        for c in range(k):
            members = [vectors[i] for i in range(n) if labels[i] == c]
            if not members:
                new_centroids.append(centroids[c])
                continue
            acc: Counter[str] = Counter()
            for m in members:
                for term, val in m.items():
                    acc[term] += val
            norm = math.sqrt(sum(v * v for v in acc.values()))
            if norm > 0:
                new_centroids.append({term: val / norm for term, val in acc.items()})
            else:
                new_centroids.append({})
        centroids = new_centroids

    cluster_terms: List[List[str]] = []
    for c in range(k):
        members = [vectors[i] for i in range(n) if labels[i] == c]
        cluster_terms.append(top_terms_from_vectors(members, 4))
    return labels, cluster_terms
