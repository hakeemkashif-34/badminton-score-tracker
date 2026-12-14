"""The free embedding model that runs locally: BAAI/bge-small-en-v1.5 through
fastembed (ONNX, no PyTorch, about 70 MB). It downloads once, the first time,
into rules/models/ (git ignores it), and runs offline after that."""

from pathlib import Path

import numpy as np

MODEL_NAME = "BAAI/bge-small-en-v1.5"
CACHE_FOLDER = Path("rules") / "models"


class LocalEmbedder:
    name = MODEL_NAME

    def __init__(self, cache_folder=CACHE_FOLDER):
        from fastembed import TextEmbedding

        self.model = TextEmbedding(MODEL_NAME, cache_dir=str(cache_folder))

    def embed(self, texts):
        return np.array(list(self.model.embed(list(texts))), dtype=np.float32)
