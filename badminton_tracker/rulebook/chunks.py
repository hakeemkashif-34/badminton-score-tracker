"""Split the rulebook's text into chunks, each tagged with its law.

The BWF Laws of Badminton start each law with a heading line like
"13. FAULTS". Text up to the next heading belongs to that law, and a long
law is split into pieces at line breaks, each keeping the law number.
Every chunk starts with "Law 13: FAULTS", so its text says where it came from.
"""

import re
from dataclasses import dataclass

MAX_CHARS = 1200

LAW_HEADING = re.compile(r"^(\d{1,2})\.\s+([A-Z][A-Z ,'’&/()\-]{2,})$")
DEFINITIONS = re.compile(r"^DEFINITIONS$")
APPENDIX = re.compile(r"^APPENDIX\s+(\d+)\b\s*[:.\-–]?\s*(.*)$", re.IGNORECASE)


@dataclass(frozen=True)
class Chunk:
    text: str
    law: str  # "13", "Definitions", "Appendix 2", or "" before the first law
    title: str
    page: int  # 1 is the first page


def heading(line):
    """(law, title) if the line starts a law, otherwise None."""
    line = line.strip()
    match = LAW_HEADING.match(line)
    if match:
        return match.group(1), match.group(2).strip()
    if DEFINITIONS.match(line):
        return "Definitions", "DEFINITIONS"
    match = APPENDIX.match(line)
    if match:
        return f"Appendix {match.group(1)}", match.group(2).strip().upper()
    return None


def label(law, title):
    if not law:
        return "Introduction"
    if law[0].isdigit():
        return f"Law {law}: {title}"
    return f"{law}: {title}" if title and title.upper() != law.upper() else law


def _pieces(lines, max_chars):
    """Group lines into pieces of at most max_chars, never cutting a line
    unless it is longer than max_chars by itself."""
    piece, size = [], 0
    for line in lines:
        while len(line) > max_chars:
            if piece:
                yield piece
                piece, size = [], 0
            yield [line[:max_chars]]
            line = line[max_chars:]
        if piece and size + len(line) + 1 > max_chars:
            yield piece
            piece, size = [], 0
        piece.append(line)
        size += len(line) + 1
    if piece:
        yield piece


def chunk_pages(pages, max_chars=MAX_CHARS):
    """pages is the text of each page, in order."""
    sections = []  # [law, title, first page, lines]
    current = None
    for page_number, text in enumerate(pages, start=1):
        for raw in text.splitlines():
            line = " ".join(raw.split())
            if not line:
                continue
            found = heading(line)
            if found is not None:
                current = [found[0], found[1], page_number, [line]]
                sections.append(current)
            else:
                if current is None:
                    current = ["", "", page_number, []]
                    sections.append(current)
                current[3].append(line)

    chunks = []
    for law, title, page, lines in sections:
        if not lines:
            continue
        name = label(law, title)
        room = max(100, max_chars - len(name) - 2)
        for number, piece in enumerate(_pieces(lines, room)):
            prefix = name if number == 0 else f"{name} (continued)"
            chunks.append(Chunk(text=prefix + "\n" + "\n".join(piece), law=law, title=title, page=page))
    return chunks
