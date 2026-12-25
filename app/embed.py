"""Dense embedder (fastembed, with an offline hashing fallback) and optional cross-encoder reranker."""
import re
import zlib
import numpy as np
from . import config


class DenseEmbedder:
    def __init__(self):
        self.model = None
        self.real = False
        self.dim = 384
        self.name = "hash"
        if config.EMBED_BACKEND != "hash":
            try:
                from fastembed import TextEmbedding
                self.model = TextEmbedding(config.EMBED_MODEL)
                self.dim = len(next(iter(self.model.embed(["probe"]))))
                self.name = re.sub(r"\W+", "_", config.EMBED_MODEL)
                self.real = True
            except Exception as e:
                print(f"[embed] could not load {config.EMBED_MODEL} ({e}); using weak hashing fallback")
        if not self.real:
            print("[embed] WARNING: hashing fallback active, semantic quality is low")

    @property
    def tag(self) -> str:
        return f"{self.name}_{self.dim}"

    def encode(self, texts: list[str]) -> np.ndarray:
        if self.real:
            v = np.array(list(self.model.embed(texts)), dtype="float32")
        else:
            v = np.zeros((len(texts), self.dim), dtype="float32")
            for r, t in enumerate(texts):
                toks = re.findall(r"\w+", t.lower())
                feats = toks + [a + "_" + b for a, b in zip(toks, toks[1:])]
                for f in feats:
                    h = zlib.crc32(f.encode())
                    v[r, h % self.dim] += 1.0 if (h >> 16) & 1 else -1.0
        return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)


class Reranker:
    """Cross-encoder: reads query and passage together, far more precise than embeddings alone."""
    def __init__(self):
        self.model = None
        self.failed = not config.RERANK

    @property
    def available(self) -> bool:
        return not self.failed

    def score(self, query: str, docs: list[str]):
        if self.failed or not docs:
            return None
        try:
            if self.model is None:
                from fastembed.rerank.cross_encoder import TextCrossEncoder
                self.model = TextCrossEncoder(config.RERANK_MODEL)
            return [float(s) for s in self.model.rerank(query, docs)]
        except Exception as e:
            print(f"[rerank] disabled: {e}")
            self.failed = True
            return None
