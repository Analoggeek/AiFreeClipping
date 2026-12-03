"""Deterministic engagement scoring + local-LLM refinement for viral moment discovery."""
from __future__ import annotations

import math
import re
from bisect import bisect_left, bisect_right
from typing import Any, Callable

from pydantic import BaseModel, Field

HOOK_WORDS = {
    "wait", "stop", "watch", "crazy", "insane", "unbelievable", "secret", "hack",
    "finally", "best", "worst", "never", "everyone", "surprise", "shocked", "epic",
    "win", "won", "winner", "goal", "goals", "score", "scored", "fail", "failed",
    "clutch", "save", "saved", "victory", "comeback", "reveal", "revealed", "impossible",
    "wow", "omg", "dekho", "dude", "kya", "जबर्दस्त", "देखो", "वाह", "शानदार", "क्या", "गजब", "बेस्ट",
}
MIN_MOMENT_SCORE = 22.0


class Suggestion(BaseModel):
    index: int = Field(ge=0)
    score: int = Field(ge=0, le=100)
    title: str
    reason: str


class RerankResult(BaseModel):
    suggestions: list[Suggestion] = Field(default_factory=list)


class Candidate(BaseModel):
    media_id: str
    start: float
    end: float
    score: float
    reasons: list[str] = Field(default_factory=list)
    title: str
    transcript: str = ""
    region: dict[str, float] | None = None
    regions: list[dict[str, float]] = Field(default_factory=list)
    region_layout: str | None = None
    split_ratio: float | None = Field(default=None, ge=0.25, le=0.75)
    outline_style: str = "clean"
    crop_path: list[list[float]] = Field(default_factory=list)


def _crop_path_window(vision: dict[str, Any] | None, start: float, end: float) -> list[list[float]]:
    """Keep a clip-local slice of the source's subject path, including exact clip edges."""
    raw = (vision or {}).get("crop_path") or []
    points: list[tuple[float, float]] = []
    for item in raw:
        try:
            t, x = float(item[0]), float(item[1])
        except (IndexError, TypeError, ValueError, OverflowError):
            continue
        if math.isfinite(t) and math.isfinite(x):
            points.append((t, max(0.0, min(1.0, x))))
    points.sort(key=lambda item: item[0])
    if not points or end <= start:
        return []
    compact: list[tuple[float, float]] = []
    for point in points:
        if compact and point[0] <= compact[-1][0]:
            compact[-1] = point
        else:
            compact.append(point)
    points = compact
    times = [point[0] for point in points]

    def at(t: float) -> float:
        if t <= times[0]:
            return points[0][1]
        if t >= times[-1]:
            return points[-1][1]
        right = bisect_right(times, t)
        left = right - 1
        t0, x0 = points[left]
        t1, x1 = points[right]
        return x0 if t1 <= t0 else x0 + (x1 - x0) * (t - t0) / (t1 - t0)

    # Binary-search the two boundaries instead of rescanning a multi-hour
    # tracking path for every candidate window.
    first_inside = bisect_right(times, start)
    after_last_inside = bisect_left(times, end)
    window = [[round(start, 6), round(at(start), 6)]]
    window.extend(
        [round(t, 6), round(x, 6)]
        for t, x in points[first_inside:after_last_inside]
    )
    window.append([round(end, 6), round(at(end), 6)])
    return window


def _bins(duration: float, step: float = 0.5) -> list[float]:
    if duration <= 0:
        return []
    return [round(i * step, 3) for i in range(int(math.ceil(duration / step)) + 1)]


def _index(times: list[float], t: float) -> int:
    if not times:
        return 0
    return min(len(times) - 1, max(0, int(t / (times[1] - times[0]) if len(times) > 1 else 0.5)))


def _finite_number(value: Any, fallback: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return fallback
    return number if math.isfinite(number) else fallback


def _add_word(
    times: list[float], speech: list[float], keywords: list[float],
    token: str, start: float, end: float, weight: float,
) -> None:
    if not times or not token:
        return
    if start > times[-1]:
        return
    start = min(times[-1], max(0.0, start))
    end = min(times[-1], max(start, end))
    start_idx = _index(times, start)
    end_idx = _index(times, end)
    for index in range(start_idx, min(len(speech), end_idx + 1)):
        speech[index] += weight
    normalized = re.sub(r"\W+", "", token.lower())
    if normalized in HOOK_WORDS:
        keywords[start_idx] += 1.5


def build_features(
    transcript: dict[str, Any] | None,
    vision: dict[str, Any] | None,
    duration: float,
    step: float = 0.5,
) -> tuple[list[float], list[float], list[float]]:
    """Return aligned speech, hook-word and visual-activity features.

    Some Whisper models and cached transcripts omit word timestamps. In that
    case, distribute each segment's recognized words across its known time
    range instead of silently treating the whole transcript as empty.
    """
    step = max(0.1, _finite_number(step, 0.5))
    times = _bins(max(0.0, _finite_number(duration)), step)
    speech = [0.0] * len(times)
    keywords = [0.0] * len(times)
    segments = transcript.get("segments", []) if isinstance(transcript, dict) else []
    if isinstance(segments, list):
        for segment in segments:
            if not isinstance(segment, dict):
                continue
            raw_words = segment.get("words")
            words = raw_words if isinstance(raw_words, list) else []
            word_entries = [
                word for word in words
                if isinstance(word, dict) and str(word.get("word") or "").strip()
            ]
            timed_words = word_entries and all(
                math.isfinite(_finite_number(word.get("start"), math.nan))
                and math.isfinite(_finite_number(word.get("end"), math.nan))
                for word in word_entries
            )
            if timed_words:
                for word in word_entries:
                    start = _finite_number(word.get("start"))
                    end = _finite_number(word.get("end"), start + 0.3)
                    weight = _finite_number(word.get("probability"), 0.8) or 0.8
                    _add_word(
                        times, speech, keywords,
                        str(word.get("word") or ""), start, end, max(0.0, weight),
                    )
                continue

            text = str(segment.get("text") or "").strip() or " ".join(
                str(word.get("word") or "") for word in word_entries
            )
            tokens = re.findall(r"[\w’']+", text, flags=re.UNICODE)
            if not tokens:
                continue
            start_value = _finite_number(segment.get("start"), math.nan)
            end_value = _finite_number(segment.get("end"), math.nan)
            if not math.isfinite(start_value) or not math.isfinite(end_value) or end_value <= start_value:
                continue
            start = max(0.0, start_value)
            end = end_value
            spacing = (end - start) / len(tokens)
            word_duration = max(0.05, min(0.3, spacing * 0.8))
            for position, token in enumerate(tokens):
                word_start = start + spacing * position
                _add_word(
                    times, speech, keywords, token, word_start,
                    min(end, word_start + word_duration), 0.65,
                )

    visual = [0.0] * len(times)
    timeline = vision.get("timeline", []) if isinstance(vision, dict) else []
    if isinstance(timeline, list):
        for sample in timeline:
            if not isinstance(sample, dict):
                continue
            sample_time = _finite_number(sample.get("t"))
            if not times or sample_time < 0 or sample_time > times[-1]:
                continue
            idx = _index(times, sample_time)
            if idx < len(visual):
                activity = max(0.0, min(1.0, _finite_number(sample.get("activity"))))
                visual[idx] = max(visual[idx], activity)
    return speech, keywords, visual


def _percentile(values: list[float], quantile: float) -> float:
    usable = sorted(value for value in values if math.isfinite(value))
    if not usable:
        return 0.0
    index = min(len(usable) - 1, max(0, math.ceil(quantile * len(usable)) - 1))
    return usable[index]


def _window_score_details(
    speech: list[float], keywords: list[float], visual: list[float],
    start_idx: int, end_idx: int, *, step: float = 0.5,
    speech_reference: float = 0.0, visual_reference: float = 0.0,
    speech_rate_reference: float | None = None,
) -> tuple[float, list[str], bool]:
    if end_idx <= start_idx:
        return 0.0, [], False
    span = speech[start_idx:end_idx] or [0.0]
    kw = keywords[start_idx:end_idx] or [0.0]
    vis = visual[start_idx:end_idx] or [0.0]
    speech_density = sum(span) / len(span)
    speech_rate = speech_density / max(step, 0.1)
    speech_peak = max(span)
    hook_hits = sum(kw) / 1.5
    hook_peak = max(kw)
    visual_mean = sum(vis) / len(vis)
    visual_peak = max(vis)

    # Scores have no fixed starting value: absent evidence is zero, while each
    # component maps to a real transcript or visual feature.
    score = (
        min(1.0, speech_rate / 3.0) * 18
        + min(1.0, speech_peak / 3.0) * 8
        + min(2.0, hook_hits) * 10
        + min(1.0, hook_peak / 1.5) * 12
        + min(1.0, visual_mean / 0.45) * 12
        + min(1.0, visual_peak) * 23
    )

    hook_evidence = hook_hits >= 0.5
    speech_threshold = max(1.4, speech_reference * 1.35, speech_reference + 0.3)
    speech_burst = speech_peak >= speech_threshold
    if speech_rate_reference is None:
        speech_rate_reference = (
            sum(max(0.0, value) for value in speech) / max(1, len(speech)) / max(step, 0.1)
        )
    fast_speech = speech_rate >= 2.5
    # A uniformly fast speaker should not create arbitrary cuts; pace qualifies
    # as local evidence only when this window also spikes above the source rate.
    fast_speech_burst = fast_speech and speech_rate >= max(
        speech_rate_reference * 1.35, speech_rate_reference + 0.5,
    )
    visual_threshold = max(0.45, visual_reference * 1.5, visual_reference + 0.15)
    visual_burst = visual_peak >= visual_threshold
    reasons: list[str] = []
    if fast_speech:
        reasons.append("fast speech pacing")
    if fast_speech_burst:
        reasons.append("fast speech burst above source baseline")
    if hook_evidence:
        reasons.append("hook or event language detected")
    if speech_burst:
        reasons.append("speech burst above source baseline")
    if visual_burst:
        reasons.append("visual activity spike")
    has_local_evidence = hook_evidence or speech_burst or fast_speech_burst or visual_burst
    return min(100.0, round(score, 2)), reasons, has_local_evidence


def window_score(
    speech: list[float], keywords: list[float], visual: list[float], start_idx: int, end_idx: int,
    *, step: float = 0.5,
) -> tuple[float, list[str]]:
    """Score one window from evidence; a featureless window scores zero."""
    score, reasons, _has_local_evidence = _window_score_details(
        speech, keywords, visual, start_idx, end_idx, step=step,
    )
    return score, reasons


def make_title(text: str, fallback: str = "Video moment") -> str:
    """Return a concise factual label, without platform-specific or promotional copy."""
    cleaned = re.sub(r"\s+", " ", str(text or "")).strip()
    sentence = re.split(r"(?<=[.!?।])\s+", cleaned, maxsplit=1)[0] if cleaned else ""
    title = sentence or str(fallback or "").strip() or "Video moment"
    return title[:100].rstrip()


def _transcript_window(segments: Any, start: float, end: float) -> str:
    """Collect source context only for a clip that was actually selected."""
    if not isinstance(segments, list):
        return ""
    texts: list[str] = []
    for segment in segments:
        if not isinstance(segment, dict):
            continue
        try:
            segment_start = float(segment.get("start", 0) or 0)
            segment_end = float(segment.get("end", 0) or 0)
        except (TypeError, ValueError, OverflowError):
            continue
        if segment_start <= end and segment_end >= start:
            texts.append(str(segment.get("text") or ""))
    return " ".join(texts).strip()



def _composition_ratio(layout: str | None, value: float | None) -> float:
    defaults = {
        "top-game-bottom-player": 0.58,
        "top-player-bottom-game": 0.42,
        "side-by-side": 0.62,
    }
    try:
        parsed = float(value) if value is not None else defaults.get(layout or "", 0.58)
    except (TypeError, ValueError, OverflowError):
        parsed = defaults.get(layout or "", 0.58)
    return max(0.25, min(0.75, parsed)) if math.isfinite(parsed) else defaults.get(layout or "", 0.58)


def propose(
    media_rows: list[dict[str, Any]],
    transcripts: dict[str, dict[str, Any]],
    visions: dict[str, dict[str, Any]],
    count: int = 5,
    min_duration: float = 15,
    max_duration: float = 60,
    platform: str = "shorts",
    regions: dict[str, list[dict[str, float]]] | None = None,
    layouts: dict[str, str] | None = None,
    focus_regions: dict[str, dict[str, float]] | None = None,
    split_ratios: dict[str, float] | None = None,
    outline_styles: dict[str, str] | None = None,
) -> list[Candidate]:
    """Rank distinct, evidence-backed moments independently for each source."""
    target_count = max(1, int(count))
    minimum = max(1.0, float(min_duration))
    maximum = max(minimum, float(max_duration))
    step = 0.5
    selected: list[Candidate] = []

    for media in media_rows:
        media_id = str(media["id"])
        duration = max(0.0, float(media.get("duration") or 0))
        if duration < minimum:
            continue
        transcript = transcripts.get(media_id) or {}
        vision_data = visions.get(media_id) or {}
        speech, keywords, visual = build_features(transcript, vision_data, duration, step)
        focus_boxes = (regions or {}).get(media_id) or []
        layout_name = (layouts or {}).get(media_id)
        split_ratio = _composition_ratio(layout_name, (split_ratios or {}).get(media_id))
        requested_outline = (outline_styles or {}).get(media_id, "clean")
        outline_style = requested_outline if requested_outline in {"none", "clean", "neon", "double"} else "clean"
        if focus_boxes:
            visual = [min(1.0, value * 1.12) for value in visual]
        speech_reference = _percentile(speech, 0.9)
        visual_reference = _percentile(visual, 0.9)
        speech_rate_reference = (
            sum(max(0.0, value) for value in speech) / max(1, len(speech)) / step
        )

        lengths = sorted({
            minimum,
            minimum + (maximum - minimum) / 3,
            minimum + (maximum - minimum) / 2,
            minimum + (maximum - minimum) * 2 / 3,
            maximum,
            30.0,
        })
        pool: list[Candidate] = []
        for length in lengths:
            if length < minimum or length > maximum or length > duration:
                continue
            width = max(1, round(length / step))
            if width > len(speech):
                continue
            for start_idx in range(0, len(speech) - width + 1):
                end_idx = start_idx + width
                score, reasons, has_local_evidence = _window_score_details(
                    speech, keywords, visual, start_idx, end_idx,
                    step=step, speech_reference=speech_reference,
                    visual_reference=visual_reference,
                    speech_rate_reference=speech_rate_reference,
                )
                if not has_local_evidence or score < MIN_MOMENT_SCORE:
                    continue
                begin = start_idx * step
                stop = min(duration, end_idx * step)
                display_reasons = list(reasons)
                if focus_boxes:
                    display_reasons.append("focused on your player/gameplay regions")
                # Ranking only needs timing, score and composition. Building
                # transcript titles and slicing tracking paths for every
                # overlapping candidate made long sources unnecessarily costly.
                pool.append(Candidate(
                    media_id=media_id,
                    start=round(begin, 2),
                    end=round(stop, 2),
                    score=score,
                    reasons=display_reasons,
                    title=str(media.get("title") or ""),
                    region=(focus_regions or {}).get(media_id) or (focus_boxes[0] if focus_boxes else None),
                    regions=focus_boxes,
                    region_layout=layout_name,
                    split_ratio=split_ratio,
                    outline_style=outline_style,
                ))

        # Choose a mix of durations and scores, while keeping every proposed cut
        # at least two seconds clear of another cut from the same source. Clips
        # from different source files may naturally share the same time range.
        pool.sort(key=lambda item: (-item.score, item.start, item.end))
        source_picks: list[Candidate] = []
        for candidate in pool:
            if any(
                candidate.start < picked.end + 2 and candidate.end > picked.start - 2
                for picked in source_picks
            ):
                continue
            source_picks.append(candidate)
            if len(source_picks) >= target_count:
                break
        selected.extend(source_picks)

    selected.sort(key=lambda item: (-item.score, item.media_id, item.start))
    selected = selected[:target_count]
    media_by_id = {str(media["id"]): media for media in media_rows}
    for candidate in selected:
        media = media_by_id[candidate.media_id]
        transcript = transcripts.get(candidate.media_id) or {}
        transcript_text = _transcript_window(
            transcript.get("segments"), candidate.start, candidate.end,
        )
        candidate.title = make_title(transcript_text, str(media.get("title") or ""))
        candidate.transcript = transcript_text[:600]
        if platform != "landscape" and not candidate.regions:
            candidate.crop_path = _crop_path_window(
                visions.get(candidate.media_id) or {}, candidate.start, candidate.end,
            )
            if candidate.crop_path:
                candidate.reasons.append("portrait framing follows a tracked subject")
    return selected


async def refine_with_llm(
    candidates: list[Candidate],
    llm: Callable,
    model: str | None = None,
) -> list[Candidate]:
    """Use one compact structured call to improve moment ranking and factual titles.

    Candidate timing and crop metadata remain source-of-truth; the model only
    returns an index, an adjusted score, and concise title/reason text.
    """
    if not candidates:
        return candidates
    limited = candidates[:8]
    summary = "\n".join(
        f"{index}. {candidate.start:.1f}-{candidate.end:.1f}s | "
        f"title: {candidate.title[:90]} | transcript: {candidate.transcript[:180]}"
        for index, candidate in enumerate(limited)
    )
    prompt = (
        "Review these video moments and rank them by engagement potential. "
        "Return one suggestion per input using its zero-based index. Keep every clip's timing unchanged. "
        "Write a concise, plain factual title under 100 characters, using only facts supported by the transcript. "
        "Do not use platform names, hashtags, promotional hooks, calls to action, or generic clickbait. "
        "Preserve the transcript's language and keep explanations short.\n"
        f"Moments:\n{summary}"
    )
    result = await llm(
        prompt,
        RerankResult,
        system="Return only schema-valid JSON. Do not invent events or alter clip timings.",
        model=model,
        temperature=0.15,
        timeout=90,
    )
    if not result or not result.suggestions:
        return candidates
    for suggestion in result.suggestions:
        if 0 <= suggestion.index < len(limited):
            candidate = limited[suggestion.index]
            candidate.score = (candidate.score + float(suggestion.score)) / 2
            if suggestion.title.strip():
                candidate.title = suggestion.title.strip()[:100]
            if suggestion.reason.strip():
                candidate.reasons = [suggestion.reason.strip()[:120]] + candidate.reasons[:1]
    candidates.sort(key=lambda item: item.score, reverse=True)
    return candidates
