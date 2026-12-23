import json

import pytest

from app import llm, main
from app.chunking import Chunk, split_document
from app.limits import RateLimiter
from app.store import DocumentStore

WORDS = ["refund", "shipping", "warranty"]


def fake_embed(texts):
    return [[text.lower().count(word) + 0.01 for word in WORDS] for text in texts]


@pytest.fixture
def store():
    result = DocumentStore()
    result.add(
        [
            Chunk("policy.pdf", 1, "Refund requests are accepted for 30 days."),
            Chunk("policy.pdf", 2, "Shipping takes five days."),
            Chunk("guide.md", 1, "The warranty lasts two years."),
        ],
        fake_embed,
    )
    return result


def test_search_returns_the_most_relevant_chunk_first(store):
    chunk, score = store.search("How long does shipping take?", fake_embed)[0]
    assert (chunk.source, chunk.page) == ("policy.pdf", 2)
    assert score > 0.9


def test_search_on_an_empty_store_finds_nothing():
    assert DocumentStore().search("refund", fake_embed) == []


def test_sources_are_listed_once(store):
    assert store.sources == ["policy.pdf", "guide.md"]


def test_long_text_is_split_into_several_chunks():
    chunks = split_document("notes.txt", ("A short sentence. " * 200).encode())
    assert len(chunks) > 1
    assert all(len(chunk.text) <= 900 for chunk in chunks)


@pytest.mark.parametrize("name,data", [("photo.png", b"x"), ("empty.txt", b"   ")])
def test_unusable_files_are_rejected(name, data):
    with pytest.raises(ValueError):
        split_document(name, data)


def test_prompt_numbers_match_the_citations(store):
    prompt = llm.build_prompt("Refund?", store.chunks[:2])
    assert "[1] policy.pdf, page 1" in prompt
    assert "[2] policy.pdf, page 2" in prompt


def test_answer_streams_citations_then_text(monkeypatch, store):
    monkeypatch.setattr(llm, "embed", fake_embed)
    monkeypatch.setattr(llm, "stream_answer", lambda question, chunks: iter(["30 ", "days [1]"]))
    events = [json.loads(line) for line in main.answer_events("What is the refund window?", store)]
    assert [event["type"] for event in events] == ["citations", "text", "text", "done"]
    assert events[0]["citations"][0]["page"] == 1


def test_provider_errors_do_not_leak_details(monkeypatch, store):
    def broken(texts):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(llm, "embed", broken)
    lines = list(main.answer_events("Refund?", store))
    assert json.loads(lines[-1])["type"] == "error"
    assert "secret" not in "".join(lines)


def test_old_sessions_are_dropped(monkeypatch):
    monkeypatch.setattr(main, "MAX_SESSIONS", 2)
    main.sessions.clear()
    for name in ["a", "b", "c"]:
        main.get_store(name)
    assert list(main.sessions) == ["b", "c"]


def test_rate_limit_resets_after_a_minute_but_keeps_the_daily_cap():
    now = [0.0]
    limiter = RateLimiter(per_minute=2, per_day=3, clock=lambda: now[0])
    assert [limiter.allow() for _ in range(3)] == [True, True, False]
    now[0] = 61
    assert [limiter.allow() for _ in range(2)] == [True, False]
    now[0] = 90_000
    assert limiter.allow()
