"""Rank text and vector matches from the same immutable Chroma collection."""

import math
import re
from collections import Counter, defaultdict


def tokens(text):
    return re.findall(r"[^\W_]+(?:[-_.][^\W_]+)*", text.casefold())


class HybridRanker:
    """BM25 postings are shared across the scenarios of one analysis."""

    def __init__(self, glossary=None):
        self.glossary = glossary or {}
        self.collection = None

    def expand(self, query):
        terms = set(tokens(query))
        aliases = [value for key, value in self.glossary.items() if key.casefold() in terms]
        return "\n".join([query, *aliases])

    def _load(self, name, store, count):
        self.collection = None
        self.rows = []
        self.postings = defaultdict(list)
        self.lengths = []
        for offset in range(0, count, 500):
            page = store.get(offset=offset, limit=500, include=["documents", "metadatas"])
            for meta, body in zip(page["metadatas"], page["documents"], strict=True):
                i = len(self.rows)
                self.rows.append((meta, body))
                words = tokens(f"{meta.get('title', '')} {meta.get('hierarchy', '')} {body}")
                self.lengths.append(len(words))
                for word, frequency in Counter(words).items():
                    self.postings[word].append((i, frequency))
        if len(self.rows) != count:
            raise ValueError("Incomplete lexical index")
        self.average = max(1, sum(self.lengths) / max(count, 1))
        self.collection = name

    def rank(self, name, store, count, query, dense, id_key, limit):
        if name != self.collection:
            self._load(name, store, count)
        scores = Counter()
        for word in sorted(set(tokens(query))):
            postings = self.postings.get(word, [])
            weight = math.log(1 + (count - len(postings) + .5) / (len(postings) + .5))
            for i, frequency in postings:
                norm = .25 + .75 * self.lengths[i] / self.average
                scores[i] += weight * frequency * 2.2 / (frequency + 1.2 * norm)
        lexical = [(*self.rows[i], None) for i, _ in scores.most_common(max(30, limit * 3))]
        # Reciprocal rank fusion. A single long requirement must not vote twice.
        combined = Counter()
        rows = {}
        for ranking in (lexical, dense):
            seen = set()
            for position, row in enumerate(ranking, 1):
                key = row[0][id_key]
                if key in seen:
                    continue
                seen.add(key)
                combined[key] += 1 / (20 + position)
                if key not in rows or id_key == "case_id":
                    rows[key] = row
        return [rows[key] for key, _ in combined.most_common(limit)]
