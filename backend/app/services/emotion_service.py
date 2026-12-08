import json
import re
from app.config import Config
from app.services.groq_service import get_groq_client

MAX_EMOTION_TOKENS = 800
MAX_SCREENPLAY_SCENES = 12
MAX_DIALOGUES_PER_BATCH = 6
MAX_DIALOGUE_BATCHES_PER_SCENE = 6

VALID_EMOTIONS = {
    "happiness",
    "sadness",
    "anger",
    "fear",
    "surprise",
    "love",
    "jealousy",
    "confusion",
    "disgust",
    "excitement",
    "guilt",
    "hope",
    "neutral",
    "uncertain",
}

VALID_INTENSITIES = {"Low", "Medium", "High"}
INTENSITY_SCORE = {"Low": 1, "Medium": 2, "High": 3}

SPEAKER_SUFFIX_RE = re.compile(r"\s*\([^)]*\)\s*$")


class EmotionValidationError(ValueError):
    """Raised when input screenplay/scene data violates Emotion Detector limits."""


class EmotionOutputError(ValueError):
    """Raised when AI output is malformed or omits required batch results."""


def normalize_speaker_name(name: str) -> str:
    """Normalize a screenplay character cue for matching against project characters."""
    cleaned = SPEAKER_SUFFIX_RE.sub("", str(name or "").strip())
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def _build_character_lookup(characters: list[dict] | None) -> dict[str, dict]:
    lookup = {}
    for ch in characters or []:
        if not isinstance(ch, dict):
            continue
        norm = normalize_speaker_name(ch.get("name") or "")
        if norm and norm not in lookup:
            lookup[norm] = ch
    return lookup


def extract_scene_dialogues(
    scene_data: dict,
    characters: list[dict] | None = None,
    scene_index: int = 1,
) -> list[dict]:
    """Extract ordered dialogue lines with speaker attribution and optional character_id."""
    if not isinstance(scene_data, dict):
        return []

    scene_id = str(scene_data.get("id") or f"sc-{scene_index}").strip()
    scene_number = str(scene_data.get("number") or scene_index).strip()
    char_lookup = _build_character_lookup(characters)

    blocks = scene_data.get("blocks")
    if not isinstance(blocks, list):
        blocks = []

    dialogues = []
    current_speaker = None
    current_parenthetical = ""
    dialogue_idx = 0

    for blk in blocks:
        if not isinstance(blk, dict):
            continue
        b_type = str(blk.get("type") or "").strip().lower()
        b_text = str(blk.get("text") or "").strip()
        if not b_text:
            continue

        if b_type == "character":
            current_speaker = b_text
            current_parenthetical = ""
        elif b_type == "parenthetical":
            current_parenthetical = b_text
        elif b_type == "dialogue":
            dialogue_idx += 1
            speaker_label = current_speaker if current_speaker else "Unknown Speaker"
            matched_char = (
                char_lookup.get(normalize_speaker_name(speaker_label))
                if current_speaker
                else None
            )
            dialogues.append(
                {
                    "dialogue_index": dialogue_idx,
                    "scene_id": scene_id,
                    "scene_number": scene_number,
                    "speaker": speaker_label,
                    "character_id": matched_char.get("id") if matched_char else None,
                    "parenthetical": current_parenthetical,
                    "text": b_text,
                }
            )
            current_parenthetical = ""
        elif b_type in {"action", "transition"}:
            current_speaker = None
            current_parenthetical = ""

    return dialogues


def _parse_json_object(raw_content: str, label: str) -> dict:
    if not raw_content or not raw_content.strip():
        raise EmotionOutputError(f"Groq returned an empty {label} response.")
    try:
        parsed = json.loads(raw_content.strip())
    except json.JSONDecodeError as exc:
        raise EmotionOutputError(f"Groq returned malformed JSON for {label}.") from exc
    if not isinstance(parsed, dict):
        raise EmotionOutputError(f"Groq {label} response must be a JSON object.")
    return parsed


def _normalize_emotion_label(val) -> str:
    cleaned = str(val or "").strip().lower()
    if cleaned in VALID_EMOTIONS:
        return cleaned
    return "uncertain"


def _normalize_emotion_list(val) -> list[str]:
    if not isinstance(val, list):
        return []
    out = []
    for item in val:
        norm = _normalize_emotion_label(item)
        if norm not in out:
            out.append(norm)
    return out


def _normalize_intensity(val) -> str:
    cleaned = str(val or "").strip().capitalize()
    if cleaned in VALID_INTENSITIES:
        return cleaned
    return "Medium"


def _format_project_context(project_context: dict | None) -> str:
    if not isinstance(project_context, dict) or not project_context:
        return "Project Context: General narrative film."
    parts = []
    if project_context.get("title"):
        parts.append(f"Title: {project_context['title']}")
    if project_context.get("genre"):
        parts.append(f"Genre: {project_context['genre']}")
    if project_context.get("tone"):
        parts.append(f"Tone: {project_context['tone']}")
    if project_context.get("screenplayTitle"):
        parts.append(f"Screenplay: {project_context['screenplayTitle']}")
    return " | ".join(parts) if parts else "Project Context: General narrative film."


def analyze_dialogue_emotions(
    scene_data: dict,
    characters: list[dict] | None = None,
    project_context: dict | None = None,
    *,
    api_key: str | None = None,
    model: str | None = None,
    scene_index: int = 1,
) -> dict:
    """Analyze every dialogue block in a scene using ordered batches."""
    if not isinstance(scene_data, dict) or not scene_data:
        raise EmotionValidationError("Valid scene data is required for dialogue emotion analysis.")

    scene_id = str(scene_data.get("id") or f"sc-{scene_index}").strip()
    scene_number = str(scene_data.get("number") or scene_index).strip()
    scene_heading = str(scene_data.get("heading") or f"SCENE {scene_number}").strip()

    dialogues = extract_scene_dialogues(scene_data, characters=characters, scene_index=scene_index)
    resolved_model = model or Config.GROQ_MODEL

    if not dialogues:
        return {
            "analysis_mode": "dialogue",
            "model": resolved_model,
            "scene_id": scene_id,
            "scene_number": scene_number,
            "scene_heading": scene_heading,
            "total_dialogues": 0,
            "dialogues": [],
            "message": "No dialogue blocks found in this scene.",
        }

    max_supported = MAX_DIALOGUES_PER_BATCH * MAX_DIALOGUE_BATCHES_PER_SCENE
    if len(dialogues) > max_supported:
        raise EmotionValidationError(
            f"Scene {scene_number} contains {len(dialogues)} dialogue lines, exceeding the "
            f"{max_supported}-line limit for reliable batch analysis."
        )

    resolved_key = api_key if api_key is not None else Config.GROQ_API_KEY
    client = get_groq_client(resolved_key)

    analyzed_items = []
    for start in range(0, len(dialogues), MAX_DIALOGUES_PER_BATCH):
        batch = dialogues[start : start + MAX_DIALOGUES_PER_BATCH]
        batch_lines = []
        for d in batch:
            cue = f" {d['parenthetical']}" if d["parenthetical"] else ""
            batch_lines.append(
                f"#{d['dialogue_index']} | {d['speaker']}{cue}: \"{d['text']}\""
            )

        system_prompt = (
            "You are a film script emotion analyst. Analyze each numbered dialogue line below. "
            "Allowed emotions: happiness, sadness, anger, fear, surprise, love, jealousy, "
            "confusion, disgust, excitement, guilt, hope, neutral, uncertain. "
            "Allowed intensities: Low, Medium, High. "
            "Include EVERY dialogue_index from the input without omitting any line. "
            "Respond ONLY with valid JSON:\n"
            '{"dialogues": [{"dialogue_index": 1, "primary_emotion": "string", '
            '"secondary_emotions": ["string"], "intensity": "Low|Medium|High", '
            '"emotional_tone": "string", "reason": "string"}]}'
        )
        user_prompt = (
            f"{_format_project_context(project_context)}\n"
            f"Scene {scene_number}: {scene_heading}\n\n"
            + "\n".join(batch_lines)
        )

        completion = client.chat.completions.create(
            model=resolved_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.25,
            max_tokens=MAX_EMOTION_TOKENS,
            response_format={"type": "json_object"},
        )

        parsed = _parse_json_object(
            (completion.choices[0].message.content or "").strip(),
            "dialogue emotion analysis",
        )
        raw_list = parsed.get("dialogues")
        if not isinstance(raw_list, list):
            raise EmotionOutputError("Groq response missing 'dialogues' array.")

        by_idx = {}
        for item in raw_list:
            if isinstance(item, dict) and item.get("dialogue_index") is not None:
                try:
                    by_idx[int(item["dialogue_index"])] = item
                except (TypeError, ValueError):
                    continue

        for src in batch:
            matched = by_idx.get(src["dialogue_index"])
            if matched is None:
                raise EmotionOutputError(
                    f"Missing emotion result for dialogue_index {src['dialogue_index']} in batch."
                )

            primary = _normalize_emotion_label(matched.get("primary_emotion"))
            secondaries = [
                e for e in _normalize_emotion_list(matched.get("secondary_emotions")) if e != primary
            ]
            analyzed_items.append(
                {
                    "dialogue_index": src["dialogue_index"],
                    "scene_id": src["scene_id"],
                    "scene_number": src["scene_number"],
                    "speaker": src["speaker"],
                    "character_id": src["character_id"],
                    "parenthetical": src["parenthetical"],
                    "dialogue_text": src["text"],
                    "primary_emotion": primary,
                    "secondary_emotions": secondaries,
                    "intensity": _normalize_intensity(matched.get("intensity")),
                    "emotional_tone": str(matched.get("emotional_tone") or "").strip() or "Measured",
                    "reason": str(matched.get("reason") or "").strip()
                    or "Inferred from dialogue phrasing and delivery context.",
                }
            )

    return {
        "analysis_mode": "dialogue",
        "model": resolved_model,
        "scene_id": scene_id,
        "scene_number": scene_number,
        "scene_heading": scene_heading,
        "total_dialogues": len(analyzed_items),
        "dialogues": analyzed_items,
    }


def analyze_scene_emotions(
    scene_data: dict,
    characters: list[dict] | None = None,
    project_context: dict | None = None,
    *,
    api_key: str | None = None,
    model: str | None = None,
    scene_index: int = 1,
) -> dict:
    """Analyze overall scene mood, atmosphere, tension, and turning points."""
    if not isinstance(scene_data, dict) or not scene_data:
        raise EmotionValidationError("Valid scene data is required for scene emotion analysis.")

    scene_id = str(scene_data.get("id") or f"sc-{scene_index}").strip()
    scene_number = str(scene_data.get("number") or scene_index).strip()
    scene_heading = str(scene_data.get("heading") or f"SCENE {scene_number}").strip()
    scene_desc = str(scene_data.get("description") or scene_data.get("summary") or "").strip()

    dialogues = extract_scene_dialogues(scene_data, characters=characters, scene_index=scene_index)
    dialogue_preview = "\n".join(
        f"- {d['speaker']}{' ' + d['parenthetical'] if d['parenthetical'] else ''}: \"{d['text']}\""
        for d in dialogues[:15]
    )

    action_lines = []
    for blk in scene_data.get("blocks") or []:
        if isinstance(blk, dict) and str(blk.get("type") or "").lower() == "action":
            txt = str(blk.get("text") or "").strip()
            if txt:
                action_lines.append(txt)
    if not action_lines and scene_data.get("action"):
        action_lines.append(str(scene_data["action"]).strip())

    resolved_key = api_key if api_key is not None else Config.GROQ_API_KEY
    resolved_model = model or Config.GROQ_MODEL
    client = get_groq_client(resolved_key)

    system_prompt = (
        "You are a film emotion analyst. Analyze the scene's overall emotional atmosphere, "
        "distinguishing individual dialogue emotions from the broader scene mood. "
        "Allowed emotions: happiness, sadness, anger, fear, surprise, love, jealousy, "
        "confusion, disgust, excitement, guilt, hope, neutral, uncertain. "
        "Allowed intensities/tension: Low, Medium, High. "
        "Respond ONLY with valid JSON:\n"
        '{"scene_summary": "string", "overall_mood": "string", "emotional_atmosphere": "string", '
        '"dominant_emotions": ["string"], "emotion_intensity": "Low|Medium|High", '
        '"tension_level": "Low|Medium|High", "emotional_turning_points": ["string"], '
        '"supporting_evidence": "string"}'
    )
    user_prompt = (
        f"{_format_project_context(project_context)}\n"
        f"Scene {scene_number}: {scene_heading}\n"
        f"Description: {scene_desc or 'N/A'}\n"
        f"Action: {' '.join(action_lines)[:600] or 'N/A'}\n"
        f"Dialogue:\n{dialogue_preview or 'No spoken dialogue in this scene.'}"
    )

    completion = client.chat.completions.create(
        model=resolved_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.25,
        max_tokens=MAX_EMOTION_TOKENS,
        response_format={"type": "json_object"},
    )

    parsed = _parse_json_object(
        (completion.choices[0].message.content or "").strip(),
        "scene emotion analysis",
    )

    dominant = _normalize_emotion_list(parsed.get("dominant_emotions"))
    if not dominant:
        dominant = ["neutral"]

    turning_points = [
        str(pt).strip()
        for pt in (parsed.get("emotional_turning_points") or [])
        if str(pt).strip()
    ]

    return {
        "analysis_mode": "scene",
        "model": resolved_model,
        "scene_id": scene_id,
        "scene_number": scene_number,
        "scene_heading": scene_heading,
        "scene_summary": str(parsed.get("scene_summary") or scene_desc or scene_heading).strip(),
        "overall_mood": str(parsed.get("overall_mood") or "Atmospheric").strip(),
        "emotional_atmosphere": str(parsed.get("emotional_atmosphere") or "Grounded dramatic tone.").strip(),
        "dominant_emotions": dominant,
        "emotion_intensity": _normalize_intensity(parsed.get("emotion_intensity")),
        "tension_level": _normalize_intensity(parsed.get("tension_level")),
        "emotional_turning_points": turning_points,
        "supporting_evidence": str(parsed.get("supporting_evidence") or "").strip()
        or "Derived from scene action, setting, and spoken beats.",
        "dialogue_count": len(dialogues),
    }


def _aggregate_character_progression(all_dialogues: list[dict]) -> list[dict]:
    """Aggregate character emotion progression across ordered scenes."""
    grouped: dict[str, dict] = {}
    for d in all_dialogues:
        speaker = d["speaker"]
        key = f"id:{d['character_id']}" if d.get("character_id") else f"name:{normalize_speaker_name(speaker)}"
        if key not in grouped:
            grouped[key] = {
                "character_id": d.get("character_id"),
                "character_name": speaker,
                "total_lines": 0,
                "emotion_counts": {},
                "peak_intensity": "Low",
                "timeline": [],
            }
        entry = grouped[key]
        entry["total_lines"] += 1
        emo = d["primary_emotion"]
        entry["emotion_counts"][emo] = entry["emotion_counts"].get(emo, 0) + 1
        if INTENSITY_SCORE.get(d["intensity"], 1) > INTENSITY_SCORE.get(entry["peak_intensity"], 1):
            entry["peak_intensity"] = d["intensity"]
        entry["timeline"].append(
            {
                "scene_id": d["scene_id"],
                "scene_number": d["scene_number"],
                "dialogue_index": d["dialogue_index"],
                "primary_emotion": emo,
                "intensity": d["intensity"],
            }
        )

    result = []
    for entry in grouped.values():
        sorted_emos = sorted(
            entry["emotion_counts"].items(), key=lambda kv: kv[1], reverse=True
        )
        result.append(
            {
                "character_id": entry["character_id"],
                "character_name": entry["character_name"],
                "total_lines": entry["total_lines"],
                "dominant_emotions": [k for k, _ in sorted_emos[:3]],
                "peak_intensity": entry["peak_intensity"],
                "timeline": entry["timeline"],
            }
        )
    return result


def analyze_complete_screenplay(
    scenes: list[dict],
    characters: list[dict] | None = None,
    project_context: dict | None = None,
    *,
    api_key: str | None = None,
    model: str | None = None,
) -> dict:
    """Run dialogue + scene emotion analysis across every scene in exact order."""
    if not isinstance(scenes, list) or not scenes:
        raise EmotionValidationError("At least one screenplay scene is required.")
    if len(scenes) > MAX_SCREENPLAY_SCENES:
        raise EmotionValidationError(
            f"Screenplay has {len(scenes)} scenes, exceeding the {MAX_SCREENPLAY_SCENES}-scene "
            "limit for complete screenplay emotion analysis."
        )

    resolved_key = api_key if api_key is not None else Config.GROQ_API_KEY
    resolved_model = model or Config.GROQ_MODEL

    scene_results = []
    all_dialogues = []
    emotion_timeline = []

    for idx, sc in enumerate(scenes, start=1):
        if not isinstance(sc, dict):
            raise EmotionValidationError(f"Invalid scene object at position {idx}.")

        dlg_res = analyze_dialogue_emotions(
            sc,
            characters=characters,
            project_context=project_context,
            api_key=resolved_key,
            model=resolved_model,
            scene_index=idx,
        )
        sc_res = analyze_scene_emotions(
            sc,
            characters=characters,
            project_context=project_context,
            api_key=resolved_key,
            model=resolved_model,
            scene_index=idx,
        )
        sc_res["dialogues"] = dlg_res["dialogues"]
        scene_results.append(sc_res)
        all_dialogues.extend(dlg_res["dialogues"])

        intensity_val = sc_res["emotion_intensity"]
        tension_val = sc_res["tension_level"]
        emotion_timeline.append(
            {
                "scene_id": sc_res["scene_id"],
                "scene_number": sc_res["scene_number"],
                "scene_heading": sc_res["scene_heading"],
                "overall_mood": sc_res["overall_mood"],
                "dominant_emotions": sc_res["dominant_emotions"],
                "emotion_intensity": intensity_val,
                "tension_level": tension_val,
                "intensity_score": INTENSITY_SCORE.get(intensity_val, 2)
                + INTENSITY_SCORE.get(tension_val, 2),
            }
        )

    max_score = max(item["intensity_score"] for item in emotion_timeline)
    min_score = min(item["intensity_score"] for item in emotion_timeline)

    emotional_peaks = [
        {
            "scene_id": item["scene_id"],
            "scene_number": item["scene_number"],
            "scene_heading": item["scene_heading"],
            "overall_mood": item["overall_mood"],
            "dominant_emotions": item["dominant_emotions"],
            "emotion_intensity": item["emotion_intensity"],
            "tension_level": item["tension_level"],
        }
        for item in emotion_timeline
        if item["intensity_score"] == max_score
    ]
    emotional_low_points = [
        {
            "scene_id": item["scene_id"],
            "scene_number": item["scene_number"],
            "scene_heading": item["scene_heading"],
            "overall_mood": item["overall_mood"],
            "dominant_emotions": item["dominant_emotions"],
            "emotion_intensity": item["emotion_intensity"],
            "tension_level": item["tension_level"],
        }
        for item in emotion_timeline
        if item["intensity_score"] == min_score
    ]

    character_progression = _aggregate_character_progression(all_dialogues)

    all_dom_counts: dict[str, int] = {}
    for item in emotion_timeline:
        for emo in item["dominant_emotions"]:
            all_dom_counts[emo] = all_dom_counts.get(emo, 0) + 1
    top_emotions = [
        k for k, _ in sorted(all_dom_counts.items(), key=lambda kv: kv[1], reverse=True)[:4]
    ]

    peak_nums = ", ".join(p["scene_number"] for p in emotional_peaks)
    low_nums = ", ".join(l["scene_number"] for l in emotional_low_points)
    summary = (
        f"Analyzed {len(scene_results)} scenes and {len(all_dialogues)} dialogue lines. "
        f"Recurring emotions: {', '.join(top_emotions) or 'neutral'}. "
        f"Emotional peak(s) in Scene(s) {peak_nums}; quieter low point(s) in Scene(s) {low_nums}."
    )

    return {
        "analysis_mode": "screenplay",
        "model": resolved_model,
        "total_scenes": len(scene_results),
        "total_dialogues": len(all_dialogues),
        "screenplay_emotional_summary": summary,
        "dominant_emotions": top_emotions,
        "emotional_peaks": emotional_peaks,
        "emotional_low_points": emotional_low_points,
        "emotion_timeline": emotion_timeline,
        "character_emotion_progression": character_progression,
        "scene_results": scene_results,
    }
