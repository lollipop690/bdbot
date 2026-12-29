"""tools/embeddings.py against a mocked Voyage AI: no network (TR-09)."""

import json

import pytest
import requests
import responses

from tools import embeddings
from tools.embeddings import URL, EmbeddingError, VoyageEmbedder, batches


@pytest.fixture
def http():
    with responses.RequestsMock() as mock:
        yield mock


def answer(*vectors):
    data = [{"index": i, "embedding": v} for i, v in enumerate(vectors)]
    return {"data": data[::-1], "usage": {"total_tokens": 7}}  # out of order on purpose


def test_documents_and_query_use_their_own_input_type(http):
    http.post(URL, json=answer([1.0], [2.0]))
    http.post(URL, json=answer([3.0]))
    e = VoyageEmbedder("vk", "voyage-4")
    assert e.documents(["a", "b"]) == [[1.0], [2.0]]
    assert e.query("q", "voyage-4-lite") == [3.0]
    first, second = (json.loads(c.request.body) for c in http.calls)
    assert first == {"input": ["a", "b"], "model": "voyage-4", "input_type": "document"}
    assert second == {"input": ["q"], "model": "voyage-4-lite", "input_type": "query"}
    assert http.calls[0].request.headers["Authorization"] == "Bearer vk"


def test_indexing_waits_out_the_rate_limit_and_a_search_waits_once(http):
    http.post(URL, status=429)
    http.post(URL, json=answer([1.0]))
    waits = []
    e = VoyageEmbedder("vk", "m", sleep=waits.append)
    assert e.documents(["a"]) == [[1.0]]
    assert waits == [embeddings.WAIT_SECONDS]
    http.replace(responses.POST, URL, status=429)
    with pytest.raises(EmbeddingError, match="busy"):
        e.query("q")
    assert len(waits) == 2  # one more, then it gives up


@pytest.mark.parametrize(
    "reply, says",
    [
        ({"status": 401, "json": {"detail": "bad key vk-secret"}}, "VOYAGE_API_KEY"),
        ({"status": 500, "body": "vk-secret"}, "500"),
        ({"status": 200, "body": "not json"}, "cannot read"),
        ({"status": 200, "json": {"data": []}}, "cannot read"),
        ({"body": requests.ConnectionError("vk-secret")}, "Could not reach"),
    ],
)
def test_errors_are_plain_and_hold_no_secret__NFR_SEC_01(http, reply, says):
    http.post(URL, **reply)
    with pytest.raises(EmbeddingError, match=says) as err:
        VoyageEmbedder("vk-secret", "m").query("q")
    assert "vk-secret" not in str(err.value)


def test_batches_stay_under_the_limits():
    made = batches(["x" * 4000] * 20 + ["y"] * 100)
    assert [t for b in made for t in b] == ["x" * 4000] * 20 + ["y"] * 100
    assert all(sum(len(t) // 4 for t in b) <= embeddings.BATCH_TOKENS for b in made)
    assert all(len(b) <= embeddings.BATCH_TEXTS for b in made)
