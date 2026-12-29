"""Rebuild the club knowledge index from club_materials/ (FR-KB-04, TR-09).

Run it after you add, change or remove a file in club_materials/:

    docker compose exec bdbot python scripts/reindex.py

The text of the files is sent to Voyage AI to make the index (VOYAGE_API_KEY in .env).
No restart is needed: the bot uses the new index for its next draft.

    python scripts/reindex.py --check
        Only list the files and chunks. Sends nothing.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from config import Config, ConfigError, load_config
from storage.vector import VectorStore
from tools.embeddings import EmbeddingError, VoyageEmbedder
from tools.knowledge import KnowledgeError, Report, read_chunks, reindex


def show(report: Report) -> None:
    for name, count in report.files.items():
        print(f"  {name}: {count} chunk(s)")
    for name, why in report.skipped.items():
        print(f"  SKIPPED {name}: {why}")


def main(
    argv: list[str],
    cfg: Config | None = None,
    folder: Path | None = None,
    embedder: VoyageEmbedder | None = None,
) -> int:
    if argv not in ([], ["--check"]):
        print(__doc__)
        return 2
    folder = folder or config.MATERIALS_DIR
    try:
        if argv:
            _, report = read_chunks(folder)
            show(report)
            print(f"{report.chunks} chunk(s) in {len(report.files)} file(s). Nothing was sent.")
            return 0
        cfg = cfg or load_config()
        if not cfg.voyage_api_key:
            print("Add VOYAGE_API_KEY to .env, run: docker compose up -d, then run this again.")
            return 1
        embedder = embedder or VoyageEmbedder(cfg.voyage_api_key, cfg.voyage_model)
        report = reindex(folder, VectorStore(config.DATA_DIR / "knowledge"), embedder)
    except ConfigError as err:
        print(f"Settings problem: {err}")
        return 1
    except (EmbeddingError, KnowledgeError) as err:
        print(f"Not indexed: {err} The old index, if any, is unchanged.")
        return 1
    show(report)
    if not report.chunks:
        print("No club text found. The bot will use [placeholders] for club facts.")
    else:
        print(f"Indexed {report.chunks} chunk(s) from {len(report.files)} file(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
