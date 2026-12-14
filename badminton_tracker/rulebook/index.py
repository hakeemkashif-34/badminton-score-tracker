"""A small local vector index of the rulebook: chunk texts and their embeddings.

    rules/<the BWF Laws of Badminton>.pdf   you put it here (git ignores it)
    rules/index/chunks.json                 made from it (git ignores it)
    rules/index/vectors.npy

The embeddings come from a free model that runs on the Mac (see
embedder.py). The index is made the first time and remade when the PDF
or the model changes.
"""

import json
from dataclasses import asdict
from pathlib import Path

import numpy as np

from badminton_tracker.rulebook.chunks import Chunk, chunk_pages

RULES_FOLDER = Path("rules")
INDEX_FOLDER_NAME = "index"


class RulebookNotFound(Exception):
    pass


def find_rulebook(folder=RULES_FOLDER):
    """The PDF in the rules folder."""
    pdfs = sorted(Path(folder).glob("*.pdf"))
    if not pdfs:
        raise RulebookNotFound("No rulebook found. Put the BWF Laws of Badminton PDF in the rules/ folder.")
    return pdfs[0]


def read_pdf_pages(path):
    from pypdf import PdfReader

    return [page.extract_text() or "" for page in PdfReader(str(path)).pages]


class RulebookIndex:
    def __init__(self, chunks, vectors, embedder_name, source=None):
        self.chunks = list(chunks)
        self.vectors = np.asarray(vectors, dtype=np.float32)
        self.embedder_name = embedder_name
        self.source = source or {}

    @classmethod
    def build(cls, chunks, embedder, source=None):
        vectors = embedder.embed([chunk.text for chunk in chunks])
        return cls(chunks, _normalise(vectors), embedder.name, source)

    def search(self, question, embedder, k=6):
        """The k chunks closest to the question, closest first, as (chunk, score)."""
        if not self.chunks:
            return []
        query = _normalise(embedder.embed([question]))[0]
        scores = self.vectors @ query
        best = np.argsort(-scores, kind="stable")[:k]
        return [(self.chunks[i], float(scores[i])) for i in best]

    def save(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        meta = {"embedder": self.embedder_name, "source": self.source,
                "chunks": [asdict(chunk) for chunk in self.chunks]}
        (folder / "chunks.json").write_text(json.dumps(meta, indent=1))
        np.save(folder / "vectors.npy", self.vectors)

    @classmethod
    def load(cls, folder):
        folder = Path(folder)
        meta = json.loads((folder / "chunks.json").read_text())
        chunks = [Chunk(**chunk) for chunk in meta["chunks"]]
        return cls(chunks, np.load(folder / "vectors.npy"), meta["embedder"], meta.get("source"))


def _normalise(vectors):
    vectors = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.where(norms == 0, 1, norms)


def _source(pdf):
    stat = pdf.stat()
    return {"pdf": pdf.name, "size": stat.st_size, "modified": stat.st_mtime}


def index_for(rules_folder, embedder):
    """The index for the PDF in rules_folder: loaded, or made and saved."""
    rules_folder = Path(rules_folder)
    pdf = find_rulebook(rules_folder)
    folder = rules_folder / INDEX_FOLDER_NAME
    source = _source(pdf)
    if (folder / "chunks.json").exists():
        try:
            index = RulebookIndex.load(folder)
            if index.embedder_name == embedder.name and index.source == source:
                return index
        except (ValueError, KeyError, OSError):
            pass  # a broken index is made again
    print(f"Making the rulebook index from {pdf.name}. This takes a minute the first time...")
    index = RulebookIndex.build(chunk_pages(read_pdf_pages(pdf)), embedder, source)
    index.save(folder)
    print(f"Saved {len(index.chunks)} chunks in {folder}")
    return index
