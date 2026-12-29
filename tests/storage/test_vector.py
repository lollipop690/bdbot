"""storage/vector.py with a real LanceDB folder and hand-made vectors (TR-09)."""

import pytest

from storage.vector import Chunk, VectorStore

CHUNKS = [
    Chunk("Mentors review", "a.md", "Projects", "Projects", "AWS", "2026", "catalogue"),
    Chunk("Live audience", "a.md", "Podcast", "Podcast"),
    Chunk("Founded in 2019", "b.pdf", "page 1"),
]
VECTORS = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


@pytest.fixture
def store(tmp_path):
    return VectorStore(tmp_path / "knowledge")


def test_no_index_is_empty_and_makes_no_folder__FR_KB_04(store):
    assert store.model() is None
    assert store.search([1.0, 0.0, 0.0]) == []
    assert not store.folder.exists()


def test_closest_first_with_every_tag__TR_09(store):
    store.replace_all(CHUNKS, VECTORS, "voyage-4")
    assert store.model() == "voyage-4"
    assert store.search([0.9, 0.1, 0.0], limit=2) == CHUNKS[:2]


def test_portfolio_filter_keeps_general_chunks__TR_09(store):
    store.replace_all(CHUNKS, VECTORS, "voyage-4")
    hits = store.search([1.0, 0.0, 0.0], portfolio="Podcast")
    assert {h.portfolio for h in hits} == {"Podcast", ""}
    assert store.search([1.0, 0.0, 0.0], portfolio="x' OR '1'='1") == [CHUNKS[2]]


def test_reindex_replaces_everything_even_the_vector_size(store):
    store.replace_all(CHUNKS, VECTORS, "voyage-4")
    store.replace_all(CHUNKS[:1], [[1.0, 0.0]], "other")
    assert store.model() == "other"
    assert store.search([1.0, 0.0]) == CHUNKS[:1]
    store.replace_all([], [], "other")
    assert store.model() is None


def test_vector_count_must_match(store):
    with pytest.raises(ValueError):
        store.replace_all(CHUNKS, VECTORS[:1], "m")
