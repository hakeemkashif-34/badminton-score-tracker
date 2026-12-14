"""The rulebook PDF is split into chunks, each tagged with its law number,
turned into embeddings and saved in a small local index that is searched
for the chunks closest to a question.

A fake embedder stands in for the local model, so no model is downloaded.
"""

import pytest

from badminton_tracker.rulebook.chunks import chunk_pages
from badminton_tracker.rulebook.index import (
    RulebookIndex,
    RulebookNotFound,
    find_rulebook,
    index_for,
    read_pdf_pages,
)
from rulebook_helpers import PAGES, FakeEmbedder, write_pdf


# Chunks


def test_each_chunk_knows_its_law():
    chunks = chunk_pages(PAGES)

    laws = [chunk.law for chunk in chunks]
    assert laws == ["", "Definitions", "9", "13", "14", "15"]  # "" is the title page
    faults = chunks[3]
    assert faults.title == "FAULTS"
    assert faults.page == 2
    assert "13.4.1 touches the net" in faults.text


def test_a_chunk_starts_with_its_law_so_the_text_says_where_it_came_from():
    chunks = chunk_pages(PAGES)

    assert chunks[3].text.startswith("Law 13: FAULTS")


def test_long_laws_are_split_and_every_piece_keeps_the_law():
    long_law = "13. FAULTS\n" + "\n".join(f"13.{n} a fault number {n} " + "word " * 30 for n in range(1, 30))

    chunks = chunk_pages([long_law], max_chars=600)

    assert len(chunks) > 1
    assert all(chunk.law == "13" for chunk in chunks)
    assert all(len(chunk.text) <= 700 for chunk in chunks)
    joined = " ".join(chunk.text for chunk in chunks)
    assert "13.29 a fault number 29" in joined  # nothing lost


def test_table_of_contents_lines_are_not_headings():
    chunks = chunk_pages(["CONTENTS\n13. FAULTS ........ 7\n14. LETS ........ 8\n13. FAULTS\nIt shall be a fault:"])

    assert [chunk.law for chunk in chunks] == ["", "13"]


# Index


def test_search_finds_the_closest_law():
    embedder = FakeEmbedder()
    index = RulebookIndex.build(chunk_pages(PAGES), embedder)

    results = index.search("my racket touches the net is it a fault", embedder, k=2)

    assert results[0][0].law == "13"
    assert len(results) == 2
    assert results[0][1] >= results[1][1]


def test_index_is_saved_and_loaded(tmp_path):
    embedder = FakeEmbedder()
    index = RulebookIndex.build(chunk_pages(PAGES), embedder)

    index.save(tmp_path / "index")
    loaded = RulebookIndex.load(tmp_path / "index")

    assert [chunk.law for chunk in loaded.chunks] == [chunk.law for chunk in index.chunks]
    assert loaded.search("let", embedder, k=1)[0][0].law == "14"


def test_pdf_pages_are_read(tmp_path):
    pdf = write_pdf(tmp_path / "laws.pdf", PAGES)

    pages = read_pdf_pages(pdf)

    assert len(pages) == 3
    assert "13.4.1" in pages[1]


def test_index_is_built_the_first_time_and_reused_after(tmp_path):
    rules = tmp_path / "rules"
    rules.mkdir()
    write_pdf(rules / "Laws of Badminton.pdf", PAGES)
    embedder = FakeEmbedder()

    first = index_for(rules, embedder)
    assert (rules / "index").is_dir()
    second = index_for(rules, embedder)

    assert [c.text for c in first.chunks] == [c.text for c in second.chunks]
    assert second.search("lands outside the boundaries", embedder, k=1)[0][0].law == "13"


def test_index_is_rebuilt_for_a_different_embedder(tmp_path):
    rules = tmp_path / "rules"
    rules.mkdir()
    write_pdf(rules / "laws.pdf", PAGES)
    index_for(rules, FakeEmbedder())

    class Other(FakeEmbedder):
        name = "other"

    assert index_for(rules, Other()).embedder_name == "other"


def test_no_pdf_says_where_to_put_it(tmp_path):
    with pytest.raises(RulebookNotFound, match="rules/"):
        find_rulebook(tmp_path)
