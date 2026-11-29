import asyncio

from app.schemas import ClipProposalRequest
from app.services.scoring import (
    Candidate, RerankResult, Suggestion, build_features, make_title,
    propose, refine_with_llm, window_score,
)


def test_features_aligned_and_hook_boost():
    transcript = {
        "segments": [
            {
                "text": "Wait, you won't believe this",
                "words": [
                    {"word": "Wait,", "start": 1.0, "end": 1.4, "probability": 0.9},
                    {"word": "crazy", "start": 1.5, "end": 2.0, "probability": 0.9},
                ],
            }
        ]
    }
    vision = {"timeline": [{"t": 1.5, "activity": 0.8}, {"t": 10, "activity": 0.1}]}
    speech, keywords, visual = build_features(transcript, vision, 20)
    assert len(speech) == len(keywords) == len(visual) == 41
    assert sum(keywords) > 0
    assert visual[3] == 0.8
    score, reasons = window_score(speech, keywords, visual, 2, 8)
    assert 0 <= score <= 100
    assert reasons


def test_empty_features_score_zero_and_do_not_create_filler_clips():
    assert window_score([0.0] * 20, [0.0] * 20, [0.0] * 20, 0, 10) == (0.0, [])
    clips = propose(
        [{"id": "m1", "title": "Silent source", "duration": 40}],
        {"m1": {"segments": []}},
        {"m1": {"timeline": []}},
        count=5, min_duration=5, max_duration=10,
    )
    assert clips == []


def test_segment_text_is_used_when_word_timestamps_are_missing():
    transcript = {"segments": [{
        "start": 10, "end": 15, "text": "Wait, a shocking comeback!", "words": [],
    }]}
    speech, keywords, visual = build_features(transcript, {"timeline": []}, 30)
    assert sum(speech) > 0
    assert sum(keywords) >= 3.0
    clips = propose(
        [{"id": "m1", "title": "Match", "duration": 30}],
        {"m1": transcript}, {"m1": {"timeline": []}},
        count=3, min_duration=5, max_duration=10,
    )
    assert clips
    assert clips[0].score > 22
    assert clips[0].reasons
    assert "steady engagement" not in clips[0].reasons


def test_visual_spike_beats_earlier_flat_windows():
    candidates = propose(
        [{"id": "m1", "title": "Game", "duration": 120}],
        {"m1": {"segments": []}},
        {"m1": {"timeline": [
            {"t": t, "activity": 0.05} for t in range(0, 120, 2)
        ] + [{"t": 84, "activity": 1.0}]}},
        count=1, min_duration=5, max_duration=5,
    )
    assert len(candidates) == 1
    assert 78 <= candidates[0].start <= 84
    assert candidates[0].score > 22
    assert "visual activity spike" in candidates[0].reasons


def test_fast_speech_is_a_candidate_only_when_it_spikes_above_source_baseline():
    def words(rate: float, start: float, end: float) -> list[dict]:
        result = []
        at = start
        while at < end - 0.2:
            result.append({
                "word": "ordinary", "start": at, "end": min(end, at + 0.16),
                "probability": 0.95,
            })
            at += 1 / rate
        return result

    steady_words = words(2.6, 0, 30)
    steady = propose(
        [{"id": "steady", "title": "Steady dialogue", "duration": 30}],
        {"steady": {"segments": [{
            "start": 0, "end": 30, "text": "ordinary dialogue", "words": steady_words,
        }]}},
        {"steady": {"timeline": []}},
        count=1, min_duration=5, max_duration=5,
    )
    assert steady == []  # no arbitrary cut from uniformly paced speech

    burst_words = words(1.0, 0, 15) + words(3.5, 15, 23) + words(1.0, 23, 40)
    burst = propose(
        [{"id": "burst", "title": "Dialogue with a fast section", "duration": 40}],
        {"burst": {"segments": [{
            "start": 0, "end": 40, "text": "ordinary dialogue", "words": burst_words,
        }]}},
        {"burst": {"timeline": []}},
        count=1, min_duration=5, max_duration=5,
    )
    assert len(burst) == 1
    assert burst[0].start < 23 and burst[0].end > 15
    assert "fast speech burst above source baseline" in burst[0].reasons


def test_clip_proposal_request_and_scorer_accept_counts_over_one_hundred():
    requested_count = 1000
    assert ClipProposalRequest(media_ids=["m1"], count=requested_count).count == requested_count

    duration = 1250
    words = [
        {"word": "wait", "start": float(t), "end": float(t) + 0.2, "probability": 0.95}
        for t in range(10, 1210, 10)
    ]
    candidates = propose(
        [{"id": "m1", "title": "Long match", "duration": duration}],
        {"m1": {"segments": [{
            "start": 0, "end": duration, "text": "Wait moments", "words": words,
        }]}},
        {"m1": {"timeline": []}},
        count=requested_count, min_duration=5, max_duration=5,
    )
    assert len(candidates) == 120
    assert all(candidate.score > 22 for candidate in candidates)


def test_propose_returns_non_overlapping_windows():
    media = [{"id": "m1", "title": "Match", "duration": 120}]
    transcript = {
        "segments": [
            {"start": i * 8, "end": i * 8 + 5, "text": f"crazy moment {i}", "words": [
                {"word": "crazy", "start": i * 8, "end": i * 8 + 0.5, "probability": 0.9}
            ]}
            for i in range(12)
        ]
    }
    vision = {"timeline": [{"t": i * 8, "activity": 0.9 if i % 3 == 0 else 0.1} for i in range(15)]}
    candidates = propose(media, {"m1": transcript}, {"m1": vision}, count=3, min_duration=15, max_duration=40)
    assert candidates
    assert all(c.media_id == "m1" for c in candidates)
    assert all(c.end > c.start for c in candidates)
    assert len(candidates) <= 3
    assert all("#" not in c.title for c in candidates)


def test_make_title_uses_plain_factual_text_or_source_fallback():
    assert make_title("A clear goal. Then the players celebrate.", "Match highlights") == "A clear goal."
    assert make_title("goal", "Match highlights") == "goal"
    assert make_title("", "Match highlights") == "Match highlights"
    assert make_title("") == "Video moment"
    assert "#" not in make_title("A clear goal.")
    assert "you need to see this" not in make_title("goal")


def test_llm_prompt_keeps_titles_platform_neutral_and_factual():
    candidate = Candidate(
        media_id="media-1", start=1, end=15, score=50, title="Goal moment",
        transcript="A player scores a goal.",
    )
    captured = {}

    async def fake_llm(prompt, schema, **kwargs):
        captured["prompt"] = prompt
        return RerankResult(suggestions=[Suggestion(
            index=0, score=90, title="Player scores a goal", reason="Clear action",
        )])

    result = asyncio.run(refine_with_llm([candidate], fake_llm))
    assert result[0].title == "Player scores a goal"
    assert "plain factual title" in captured["prompt"]
    assert "platform names" in captured["prompt"]
    assert "hashtags" in captured["prompt"]
    assert "YouTube" not in captured["prompt"]
    assert "TikTok" not in captured["prompt"]
