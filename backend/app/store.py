"""An in-memory FAISS index for one user session."""

from collections.abc import Callable

import faiss
import numpy as np

from .chunking import Chunk

Embed = Callable[[list[str]], list[list[float]]]


def unit_vectors(vectors: list[list[float]]) -> np.ndarray:
    array = np.asarray(vectors, dtype="float32")
    return array / np.maximum(np.linalg.norm(array, axis=1, keepdims=True), 1e-12)


class DocumentStore:
    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self.index = None

    @property
    def sources(self) -> list[str]:
        return list(dict.fromkeys(chunk.source for chunk in self.chunks))

    def add(self, chunks: list[Chunk], embed: Embed) -> None:
        vectors = unit_vectors(embed([chunk.text for chunk in chunks]))
        if self.index is None:
            # Inner product of unit vectors is cosine similarity.
            self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)
        self.chunks.extend(chunks)

    def search(self, question: str, embed: Embed, limit: int = 5) -> list[tuple[Chunk, float]]:
        if self.index is None:
            return []
        scores, positions = self.index.search(unit_vectors(embed([question])), min(limit, len(self.chunks)))
        return [(self.chunks[i], float(score)) for i, score in zip(positions[0], scores[0]) if i >= 0]
