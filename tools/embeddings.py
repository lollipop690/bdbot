"""Voyage AI embeddings (TR-09): text in, vectors out, over the REST API.

Errors carry fixed, plain text only: never the key or the service's raw answer.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

import requests

log = logging.getLogger(__name__)

URL = "https://api.voyageai.com/v1/embeddings"
TIMEOUT = 30
BATCH_TEXTS = 64
BATCH_TOKENS = 8000  # stays under the lowest rate limit (10,000 tokens a minute)
WAIT_SECONDS = 25  # the lowest rate limit is 3 requests a minute


class EmbeddingError(Exception):
    """Voyage AI could not be used. The message says what to do."""


def rough_tokens(text: str) -> int:
    """About 4 characters a token in English; close enough to size chunks and batches."""
    return max(1, len(text) // 4)


def batches(texts: list[str]) -> list[list[str]]:
    out: list[list[str]] = []
    size = 0
    for text in texts:
        tokens = rough_tokens(text)
        if not out or len(out[-1]) >= BATCH_TEXTS or size + tokens > BATCH_TOKENS:
            out.append([])
            size = 0
        out[-1].append(text)
        size += tokens
    return out


class VoyageEmbedder:
    def __init__(self, api_key: str, model: str, sleep: Callable[[float], None] = time.sleep):
        self._key = api_key
        self.model = model
        self._sleep = sleep

    def documents(self, texts: list[str]) -> list[list[float]]:
        """Vectors for indexing. Waits and tries again when the rate limit is reached."""
        vectors: list[list[float]] = []
        for batch in batches(texts):
            vectors += self._embed(batch, "document", self.model, waits=4)
        return vectors

    def query(self, text: str, model: str | None = None) -> list[float]:
        """The vector for one search, with the model the index was made with. Waits once at most."""
        return self._embed([text], "query", model or self.model, waits=1)[0]

    def _embed(self, texts: list[str], kind: str, model: str, waits: int) -> list[list[float]]:
        for left in range(waits, -1, -1):
            try:
                res = requests.post(
                    URL,
                    headers={"Authorization": f"Bearer {self._key}"},
                    json={"input": texts, "model": model, "input_type": kind},
                    timeout=TIMEOUT,
                )
            except requests.RequestException:
                raise EmbeddingError("Could not reach Voyage AI. Check the internet.") from None
            if res.status_code != 429 or not left:
                break
            log.info("Voyage AI rate limit reached; waiting %d seconds", WAIT_SECONDS)
            self._sleep(WAIT_SECONDS)
        if res.status_code in (401, 403):
            raise EmbeddingError("Voyage AI did not accept the key. Check VOYAGE_API_KEY in .env.")
        if res.status_code == 429:
            raise EmbeddingError("Voyage AI is busy or your limit is reached. Try again later.")
        if res.status_code != 200:
            raise EmbeddingError(f"Voyage AI returned an error ({res.status_code}).")
        try:
            body = res.json()
            rows = sorted(body["data"], key=lambda d: d["index"])
            vectors = [row["embedding"] for row in rows]
        except (ValueError, KeyError, TypeError):
            raise EmbeddingError("Voyage AI sent an answer the bot cannot read.") from None
        if len(vectors) != len(texts):
            raise EmbeddingError("Voyage AI sent an answer the bot cannot read.")
        log.info(
            "embedded %d text(s) with %s: %s tokens",
            len(texts),
            model,
            (body.get("usage") or {}).get("total_tokens", "?"),
        )
        return vectors
