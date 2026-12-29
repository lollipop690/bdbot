"""The club knowledge index: a LanceDB folder under data/ (TR-09, NFR-DATA-01).

Only text chunks, their tags and their vectors live here; it can always be rebuilt from
club_materials/ with scripts/reindex.py. LanceDB is imported on first use, so the bot
starts and works without an index (FR-KB-04).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

TABLE = "club_chunks"


@dataclass(frozen=True)
class Chunk:
    """One piece of a club file. Empty tags mean "not known"; no portfolio = general."""

    text: str
    file: str  # path inside club_materials/, cited as the source (FR-KB-02)
    section: str = ""
    portfolio: str = ""
    partner: str = ""
    date: str = ""
    type: str = ""


FIELDS = tuple(Chunk.__dataclass_fields__)


class VectorStore:
    def __init__(self, folder: Path):
        self.folder = folder

    def _table(self):
        """The table as it is now (a re-index may have replaced it), or None."""
        if not self.folder.is_dir():
            return None
        import lancedb

        db = lancedb.connect(self.folder)
        return db.open_table(TABLE) if TABLE in db.list_tables().tables else None

    def replace_all(self, chunks: list[Chunk], vectors: list[list[float]], model: str) -> None:
        """Swap the whole index in one step; searches see the old or the new one."""
        import lancedb

        if len(chunks) != len(vectors):
            raise ValueError("one vector is needed for each chunk")
        self.folder.mkdir(parents=True, exist_ok=True)
        db = lancedb.connect(self.folder)
        if not chunks:
            db.drop_table(TABLE, ignore_missing=True)
            return
        rows = [
            {**{f: getattr(c, f) for f in FIELDS}, "model": model, "vector": v}
            for c, v in zip(chunks, vectors, strict=True)
        ]
        db.create_table(TABLE, data=rows, mode="overwrite")

    def model(self) -> str | None:
        """The embedding model the index was made with; None when there is no index."""
        table = self._table()
        if table is None:
            return None
        rows = table.search().select(["model"]).limit(1).to_list()
        return rows[0]["model"] if rows else None

    def search(
        self, vector: list[float], limit: int = 5, portfolio: str | None = None
    ) -> list[Chunk]:
        """The closest chunks; with a portfolio, that portfolio's and the general ones."""
        table = self._table()
        if table is None:
            return []
        query = table.search(vector).distance_type("cosine")
        if portfolio:
            name = portfolio.replace("'", "''")
            query = query.where(f"portfolio IN ('{name}', '')", prefilter=True)
        rows = query.select([*FIELDS, "_distance"]).limit(limit).to_list()
        return [Chunk(**{f: row[f] for f in FIELDS}) for row in rows]
