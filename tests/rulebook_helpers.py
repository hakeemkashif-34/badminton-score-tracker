"""Fakes for the rulebook tests: a few laws written like the BWF Laws of
Badminton, a tiny PDF made from text, and an embedder that needs no model."""

import hashlib
import re

import numpy as np

PAGES = [
    "LAWS OF BADMINTON\nDEFINITIONS\nPlayer Any person playing Badminton.\nRally A sequence of one or more "
    "strokes starting with the service until the shuttle ceases to be in play.",
    "9. SERVICE\n9.1 In a correct service:\n9.1.1 neither side shall cause undue delay to the delivery of "
    "the service once the server and the receiver are ready for the service.\n"
    "13. FAULTS\nIt shall be a fault:\n13.3 if in play, the shuttle:\n13.3.1 lands outside the boundaries "
    "of the court (i.e. not on or within the boundary lines);\n13.4 if in play, a player:\n13.4.1 touches "
    "the net or its supports with racket, person or dress;",
    "14. LETS\n14.1 Let is called by the Umpire, or by a player (if there is no Umpire), to halt play.\n"
    "15. SHUTTLE NOT IN PLAY\nA shuttle is not in play when:\n15.1 it strikes the net and remains "
    "attached there or suspended on top of the net;",
]


def words(text):
    return re.findall(r"[a-z]+", text.lower())


class FakeEmbedder:
    """Bag of words, hashed into 64 numbers: texts sharing words are close."""

    name = "fake"
    size = 64

    def embed(self, texts):
        vectors = np.zeros((len(texts), self.size), dtype=np.float32)
        for row, text in enumerate(texts):
            for word in words(text):
                vectors[row, int(hashlib.md5(word.encode()).hexdigest(), 16) % self.size] += 1
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / np.where(norms == 0, 1, norms)


def _escape(line):
    return line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def write_pdf(path, pages):
    """A real PDF with one page of plain text per item in pages."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for text in pages:
        lines = "".join(f"({_escape(line)}) Tj T* " for line in text.split("\n"))
        stream = f"BT /F1 10 Tf 12 TL 40 800 Td {lines}ET"
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        content = len(objects)
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                       f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content} 0 R >>")
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(out)
    return path
