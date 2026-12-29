"""tools/knowledge.py and scripts/reindex.py: files to tagged chunks to answers
(TR-09, FR-KB-01 to 04). A word-count embedder stands in for Voyage AI."""

import importlib.util
import json
from pathlib import Path

import pytest
from pptx import Presentation
from reportlab.pdfgen import canvas

import config
from storage.vector import Chunk, VectorStore
from tests.agents.test_base import make_cfg
from tools.embeddings import EmbeddingError, rough_tokens
from tools.knowledge import (
    MAX_TOKENS,
    TO_ADD,
    ClubKnowledge,
    KnowledgeError,
    portfolio_in,
    read_chunks,
    reindex,
)

ROOT = Path(__file__).resolve().parent.parent.parent
spec = importlib.util.spec_from_file_location("reindex_cli", ROOT / "scripts" / "reindex.py")
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)

WORDS = ("mentor", "podcast", "hackathon", "workshop", "founded")
PROFILE = """# Club
Founded in 2019.
## Portfolios
### Projects (catalogue: Industry Projects)
A mentor joins.
#### Past work
Built a mentor tool.
### Podcast
A podcast with a live audience.
## Contact
Email us.
"""


class WordEmbedder:
    model = "fake"
    fail = False

    def _vector(self, text):
        return [0.01 + text.lower().count(w) for w in WORDS]

    def documents(self, texts):
        if self.fail:
            raise EmbeddingError("Voyage AI is busy.")
        return [self._vector(t) for t in texts]

    def query(self, text, model=None):
        if self.fail:
            raise EmbeddingError("Voyage AI is busy.")
        return self._vector(text)


@pytest.fixture
def folder(tmp_path):
    path = tmp_path / "club_materials"
    path.mkdir()
    (path / ".gitkeep").touch()
    return path


@pytest.fixture
def club(folder, tmp_path):
    return ClubKnowledge(folder, VectorStore(tmp_path / "knowledge"), WordEmbedder())


def test_portfolio_in_headings():
    assert portfolio_in("Projects (catalogue: Industry Projects)") == "Projects"
    assert portfolio_in("learning workshops: Monthly Hacks") == "Learning workshops"
    assert portfolio_in("Projects with industry") == ""


def test_markdown_chunks_carry_portfolio_date_and_type__TR_09(folder):
    (folder / "decks").mkdir()
    (folder / "decks" / "profile-2026-03.md").write_text(PROFILE)
    chunks, report = read_chunks(folder)
    assert [c.portfolio for c in chunks] == ["", "Projects", "Podcast", ""]
    assert "Built a mentor tool" in chunks[1].text  # a sub-heading keeps its portfolio
    assert {(c.file, c.date, c.type) for c in chunks} == {
        ("decks/profile-2026-03.md", "2026-03", "decks")
    }
    assert report.files == {"decks/profile-2026-03.md": 4}


def test_long_text_is_cut_to_size_and_nothing_is_lost__TR_09(folder):
    text = "\n\n".join(f"Paragraph {i} " + "word " * 60 for i in range(60))
    (folder / "long.txt").write_text(text + "z" * 9000)
    chunks, _ = read_chunks(folder)
    sizes = [rough_tokens(c.text) for c in chunks]
    assert max(sizes) <= MAX_TOKENS and min(sizes[:-1]) >= MAX_TOKENS // 2
    joined = "".join("".join(c.text.split()) for c in chunks)
    assert joined == "".join((text + "z" * 9000).split())


def test_pdf_and_pptx_are_read_page_by_page(folder):
    pdf = canvas.Canvas(str(folder / "cat.pdf"))
    pdf.drawString(50, 700, "Hackathons")
    pdf.drawString(50, 680, "900 participants")
    pdf.showPage()
    pdf.drawString(50, 700, "Our partners")
    pdf.save()
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[5])
    slide.shapes.title.text = "Podcast"
    table = slide.shapes.add_table(1, 2, 0, 0, 100, 100).table
    table.cell(0, 0).text, table.cell(0, 1).text = "Episodes", "12"
    deck.save(folder / "deck.pptx")
    chunks, _ = read_chunks(folder)
    assert [(c.file, c.section, c.portfolio) for c in chunks] == [
        ("cat.pdf", "page 1", "Hackathons"),
        ("cat.pdf", "page 2", ""),
        ("deck.pptx", "slide 1", "Podcast"),
    ]
    assert "900 participants" in chunks[0].text and "Episodes | 12" in chunks[2].text


def test_bad_files_are_skipped_with_a_reason(folder):
    (folder / "good.md").write_text("Hello")
    (folder / "bad.pdf").write_bytes(b"not a pdf")
    (folder / "photo.png").write_bytes(b"x")
    (folder / "empty.txt").touch()
    chunks, report = read_chunks(folder)
    assert [c.file for c in chunks] == ["good.md"]
    assert set(report.skipped) == {"bad.pdf", "photo.png", "empty.txt"}


def test_tags_file_sets_tags__TR_09(folder):
    (folder / "a.txt").write_text("Text")
    (folder / "tags.json").write_text(json.dumps({"a.txt": {"partner": "AWS", "date": "2025"}}))
    chunks, _ = read_chunks(folder)
    assert chunks == [Chunk("Text", "a.txt", partner="AWS", date="2025")]


@pytest.mark.parametrize(
    "tags", ["[1]", "{", '{"a": {"colour": "x"}}', '{"a": {"portfolio": "Events"}}']
)
def test_wrong_tags_file_is_explained(folder, tags):
    (folder / "tags.json").write_text(tags)
    with pytest.raises(KnowledgeError, match="tags.json"):
        read_chunks(folder)


async def test_search_gives_text_with_its_source_file__FR_KB_02(folder, club):
    (folder / "profile.md").write_text(PROFILE)
    assert not await club.ready()
    reindex(folder, club.store, club.embedder)
    assert await club.ready()
    hits = await club.search_club_knowledge("podcast")
    assert hits[0]["file"] == "profile.md" and hits[0]["portfolio"] == "Podcast"
    assert "partner" not in hits[0]  # unknown tags are left out
    hits = await club.search_club_knowledge("podcast", "Projects")
    assert all(h.get("portfolio", "Projects") == "Projects" for h in hits)
    with pytest.raises(KnowledgeError, match="must be one of"):
        await club.search_club_knowledge("x", "Events")


async def test_a_deleted_file_is_not_found_even_before_the_reindex(folder, club):
    (folder / "profile.md").write_text(PROFILE)
    reindex(folder, club.store, club.embedder)
    (folder / "profile.md").unlink()
    assert await club.search_club_knowledge("podcast") == []


async def test_failed_reindex_keeps_the_old_index(folder, club):
    (folder / "profile.md").write_text(PROFILE)
    reindex(folder, club.store, club.embedder)
    club.embedder.fail = True
    with pytest.raises(EmbeddingError):
        reindex(folder, club.store, club.embedder)
    club.embedder.fail = False
    assert await club.search_club_knowledge("podcast")


async def test_descriptions_come_from_the_files__FR_KB_01(folder, club):
    (folder / "profile.md").write_text(PROFILE)
    got = {d["portfolio"]: d for d in await club.portfolio_descriptions()}
    assert got["Projects"]["file"] == "profile.md"
    assert "A mentor joins." in got["Projects"]["description"]
    assert got["Hackathons"] == {"portfolio": "Hackathons", "description": TO_ADD, "file": None}


async def test_empty_folder_and_no_key_still_work__FR_KB_04(folder, tmp_path):
    club = ClubKnowledge(folder, VectorStore(tmp_path / "k"), None)
    assert [d["description"] for d in await club.portfolio_descriptions()] == [TO_ADD] * 4
    assert await club.files() == set() and not await club.ready()
    gone = ClubKnowledge(folder / "missing", VectorStore(tmp_path / "k"), None)
    assert len(await gone.portfolio_descriptions()) == 4


async def test_keanes_profile_describes_all_four_portfolios__FR_KB_01(tmp_path):
    club = ClubKnowledge(config.MATERIALS_DIR, VectorStore(tmp_path / "k"), None)
    assert all(d["description"] != TO_ADD for d in await club.portfolio_descriptions())


# --- scripts/reindex.py ---


def test_check_sends_nothing(folder, capsys):
    (folder / "a.md").write_text("Hello")
    assert cli.main(["--check"], folder=folder) == 0
    assert "Nothing was sent" in capsys.readouterr().out


def test_script_indexes_and_reports(folder, capsys, data_dir):
    (folder / "a.md").write_text("Hello")
    cfg = make_cfg(voyage_api_key="vk")
    assert cli.main([], cfg, folder, WordEmbedder()) == 0
    assert "Indexed 1 chunk(s) from 1 file(s)" in capsys.readouterr().out
    assert VectorStore(data_dir / "knowledge").model() == "fake"


def test_script_without_a_key_says_what_to_do(folder, capsys):
    assert cli.main([], make_cfg(), folder) == 1
    assert "Add VOYAGE_API_KEY" in capsys.readouterr().out


def test_script_reports_a_failure(folder, capsys):
    (folder / "a.md").write_text("Hello")
    embedder = WordEmbedder()
    embedder.fail = True
    assert cli.main([], make_cfg(voyage_api_key="vk"), folder, embedder) == 1
    assert "The old index, if any, is unchanged" in capsys.readouterr().out
