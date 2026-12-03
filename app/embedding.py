"""Lazy loading of the small open-source CPU embedding model."""
from functools import lru_cache
from fastembed import TextEmbedding


@lru_cache(maxsize=1)
def model():
    return TextEmbedding(model_name="BAAI/bge-small-en-v1.5")


def embed(text: str):
    return next(iter(model().embed([text]))).tolist()
