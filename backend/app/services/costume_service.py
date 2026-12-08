import json
import re
from app.config import Config
from app.services.groq_service import get_groq_client

MAX_COSTUME_TOKENS = 800
MAX_SCREENPLAY_SCENES = 12
BATCH_SCENE_SIZE = 1

VALID_CONFIDENCES = {"Low", "Medium", "High"}

COSTUME_BUDGET_DISCLAIMER = (
    "Indicative AI-generated costume planning estimates in INR only — not actual "
    "tailoring, rental, or wardrobe vendor quotations."
)

SPEAKER_SUFFIX_RE = re.compile(r"\s*\([^)]*\)\s*$")


class CostumeValidationError(ValueError):
    """Raised when screenplay input violates Costume Planner limits."""


class CostumeOutputError(ValueError):
    """Raised when AI output is malformed or missing required structure."""


def normalize_character_name(name: str) -> str:
    cleaned = SPEAKER_SUFFIX_RE.sub("", str(name or "").strip())
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def _parse_non_negative_inr(val) -> int:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return max(0, int(round(val)))
    if isinstance(val, str):
        digits = "".join(ch for ch in val if ch.isdigit())
        if digits:
            return max(0, int(digits))
    return 0


def _normalize_str_list(val) -> list[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str) and val.strip():
        return [x.strip() for x in val.split(",") if x.strip()]
    return []


def _normalize_confidence(val) -> str:
    cleaned = str(val or "").strip().capitalize()
    return cleaned if cleaned in VALID_CONFIDENCES else "Medium"


def _parse_json_object(raw_content: str) -> dict:
    if not raw_content or not raw_content.strip():
        raise CostumeOutputError("Groq returned an empty costume analysis response.")
    try:
        parsed = json.loads(raw_content.strip())
    except json.JSONDecodeError as exc:
        raise CostumeOutputError("Groq returned malformed JSON for costume analysis.") from exc
    if not isinstance(parsed, dict):
        raise CostumeOutputError("Groq costume response must be a JSON object.")
    return parsed


def _format_scene_compact(
    scene: dict,
    idx: int,
    scene_analysis_map: dict[str, dict],
    max_chars: int = 550,
) -> str:
    sc_id = str(scene.get("id") or f"sc-{idx}")
    num = scene.get("number") or idx
    heading = str(scene.get("heading") or f"SCENE {num}").strip()
    desc = str(scene.get("description") or scene.get("summary") or "").strip()
    lines = [f"Scene {num} ({sc_id}): {heading}"]
    if desc:
        lines.append(f"Summary: {desc}")

    sa = scene_analysis_map.get(sc_id)
    if isinstance(sa, dict):
        loc = sa.get("location") or sa.get("setting")
        tod = sa.get("timeOfDay") or sa.get("time_of_day")
        if loc or tod:
            lines.append(f"Context: {loc or ''} {tod or ''}".strip())

    blocks = scene.get("blocks") or []
    if isinstance(blocks, list) and blocks:
        parts = []
        current_speaker = None
        for blk in blocks:
            if not isinstance(blk, dict):
                continue
            b_type = str(blk.get("type") or "").strip().lower()
            b_text = str(blk.get("text") or "").strip()
            if not b_text:
                continue
            if b_type == "character":
                current_speaker = b_text
            elif b_type == "dialogue":
                parts.append(f"{current_speaker or 'Unknown Speaker'}: \"{b_text}\"")
            elif b_type == "action":
                parts.append(f"[ACTION] {b_text}")
        if parts:
            lines.append(" | ".join(parts))

    joined = "\n".join(lines)
    if len(joined) > max_chars:
        return joined[: max_chars - 3].rstrip() + "..."
    return joined


def _analyze_costume_batch(
    batch_scenes: list[dict],
    *,
    start_index: int,
    char_lookup: dict[str, dict],
    scene_analysis_map: dict[str, dict],
    project_context: dict | None,
    previous_outfits_hint: dict[str, str],
    api_key: str,
    model: str,
) -> tuple[list[dict], dict]:
    client = get_groq_client(api_key)
    char_profiles = "\n".join(
        f"- {c['name']} ({c.get('role', 'Role')}): {c.get('appearance', '')} {c.get('backstory', '')}".strip()
        for c in char_lookup.values()
    ) or "Infer characters from screenplay."

    per_scene = max(240, min(580, 2200 // max(1, len(batch_scenes))))
    scene_texts = [
        _format_scene_compact(sc, start_index + i, scene_analysis_map, max_chars=per_scene)
        for i, sc in enumerate(batch_scenes)
    ]

    prev_hint = (
        "; ".join(f"{k}: {v}" for k, v in previous_outfits_hint.items())
        if previous_outfits_hint
        else "None (start of screenplay)"
    )

    system_prompt = (
        "You are a film costume designer. Recommend practical costumes for EVERY relevant character "
        "in EVERY scene provided. Track costume continuity: keep the same outfit across continuous "
        "scenes, only change outfits when a new day/event warrants it (or label creative suggestion). "
        "Estimate realistic Indian film production costume costs in INR. "
        "Keep every field concise (1 short phrase or sentence) so the JSON fits within token limits. "
        "Respond ONLY with valid JSON:\n"
        "{\n"
        '  "overall_summary": "string",\n'
        '  "low_budget_alternatives": ["string"],\n'
        '  "production_recommendations": ["string"],\n'
        '  "costumes": [\n'
        "    {\n"
        '      "scene_number": "1",\n'
        '      "scene_heading": "string",\n'
        '      "character_name": "string",\n'
        '      "costume_description": "string",\n'
        '      "clothing_type": "string",\n'
        '      "main_colors": ["string"],\n'
        '      "fabrics_materials": ["string"],\n'
        '      "footwear": "string",\n'
        '      "accessories": ["string"],\n'
        '      "hair_and_makeup": "string",\n'
        '      "costume_condition": "clean|dirty|wet|torn|damaged|weathered",\n'
        '      "reason": "string",\n'
        '      "continuity_notes": "string",\n'
        '      "costume_changes": "string",\n'
        '      "estimated_cost_inr": 2500,\n'
        '      "confidence": "Low|Medium|High"\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    ctx = project_context or {}
    user_prompt = (
        f"Project: {ctx.get('title', 'Untitled')} | Genre: {ctx.get('genre', 'Drama')} | "
        f"Tone: {ctx.get('tone', 'Cinematic')} | Visual Style: {ctx.get('visualStyle', '')}\n"
        f"Characters:\n{char_profiles}\n"
        f"Previous Outfits: {prev_hint}\n\n"
        + "\n---\n".join(scene_texts)
    )

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=MAX_COSTUME_TOKENS,
        response_format={"type": "json_object"},
    )

    parsed = _parse_json_object((completion.choices[0].message.content or "").strip())
    raw_costumes = parsed.get("costumes")
    if not isinstance(raw_costumes, list):
        raise CostumeOutputError("Groq response missing 'costumes' array.")

    normalized = []
    for item in raw_costumes:
        if not isinstance(item, dict):
            continue
        raw_char = str(item.get("character_name") or "Unknown Character").strip()
        norm_char = normalize_character_name(raw_char)
        matched = char_lookup.get(norm_char)

        normalized.append(
            {
                "scene_number": str(item.get("scene_number") or start_index).strip(),
                "scene_heading": str(item.get("scene_heading") or f"SCENE {start_index}").strip(),
                "character_name": matched["name"] if matched else raw_char,
                "character_id": matched["id"] if matched else None,
                "costume_description": str(item.get("costume_description") or "").strip()
                or "Practical contemporary wardrobe suited to scene context.",
                "clothing_type": str(item.get("clothing_type") or "Contemporary").strip(),
                "main_colors": _normalize_str_list(item.get("main_colors")) or ["Neutral"],
                "fabrics_materials": _normalize_str_list(item.get("fabrics_materials")) or ["Cotton"],
                "footwear": str(item.get("footwear") or "Practical footwear").strip(),
                "accessories": _normalize_str_list(item.get("accessories")),
                "hair_and_makeup": str(item.get("hair_and_makeup") or "Naturalistic continuity look").strip(),
                "costume_condition": str(item.get("costume_condition") or "clean").strip().lower(),
                "reason": str(item.get("reason") or "Matches character role and scene setting.").strip(),
                "continuity_notes": str(item.get("continuity_notes") or "Maintain continuity with adjacent scenes.").strip(),
                "costume_changes": str(item.get("costume_changes") or "No change / initial look").strip(),
                "estimated_cost_inr": _parse_non_negative_inr(item.get("estimated_cost_inr")),
                "confidence": _normalize_confidence(item.get("confidence")),
            }
        )

    meta = {
        "summary": str(parsed.get("overall_summary") or "").strip(),
        "low_budget_alternatives": _normalize_str_list(parsed.get("low_budget_alternatives")),
        "production_recommendations": _normalize_str_list(parsed.get("production_recommendations")),
    }
    return normalized, meta


def analyze_costumes(
    scenes: list[dict],
    characters: list[dict] | None = None,
    scene_analyses: list[dict] | None = None,
    project_context: dict | None = None,
    *,
    api_key: str | None = None,
    model: str | None = None,
) -> dict:
    """Analyze screenplay scenes & characters to produce costume & continuity plan in INR."""
    if not isinstance(scenes, list) or not scenes:
        raise CostumeValidationError("At least one screenplay scene is required.")
    if len(scenes) > MAX_SCREENPLAY_SCENES:
        raise CostumeValidationError(
            f"Screenplay has {len(scenes)} scenes, exceeding the {MAX_SCREENPLAY_SCENES}-scene "
            "limit for costume planning."
        )

    resolved_key = api_key if api_key is not None else Config.GROQ_API_KEY
    resolved_model = model or Config.GROQ_MODEL

    char_lookup: dict[str, dict] = {}
    for ch in characters or []:
        if not isinstance(ch, dict):
            continue
        norm = normalize_character_name(ch.get("name") or "")
        if norm and norm not in char_lookup:
            char_lookup[norm] = ch

    sa_map: dict[str, dict] = {}
    for sa in scene_analyses or []:
        if isinstance(sa, dict) and sa.get("sceneId"):
            sa_map[str(sa["sceneId"])] = sa.get("analysis") or {}

    all_entries = []
    summaries = []
    alternatives = []
    recommendations = []
    previous_outfits: dict[str, str] = {}

    for start in range(0, len(scenes), BATCH_SCENE_SIZE):
        batch = scenes[start : start + BATCH_SCENE_SIZE]
        batch_entries, meta = _analyze_costume_batch(
            batch,
            start_index=start + 1,
            char_lookup=char_lookup,
            scene_analysis_map=sa_map,
            project_context=project_context,
            previous_outfits_hint=previous_outfits,
            api_key=resolved_key,
            model=resolved_model,
        )
        all_entries.extend(batch_entries)
        for entry in batch_entries:
            previous_outfits[entry["character_name"]] = entry["costume_description"][:120]
        if meta["summary"]:
            summaries.append(meta["summary"])
        for alt in meta["low_budget_alternatives"]:
            if alt not in alternatives:
                alternatives.append(alt)
        for rec in meta["production_recommendations"]:
            if rec not in recommendations:
                recommendations.append(rec)

    # Order-preserving scene-wise grouping
    scene_wise_map: dict[str, dict] = {}
    for idx, sc in enumerate(scenes, start=1):
        sc_num = str(sc.get("number") or idx).strip()
        sc_head = str(sc.get("heading") or f"SCENE {sc_num}").strip()
        scene_wise_map[sc_num] = {
            "scene_number": sc_num,
            "scene_heading": sc_head,
            "costumes": [],
            "scene_budget_inr": 0,
        }

    for entry in all_entries:
        sc_num = entry["scene_number"]
        if sc_num not in scene_wise_map:
            scene_wise_map[sc_num] = {
                "scene_number": sc_num,
                "scene_heading": entry["scene_heading"],
                "costumes": [],
                "scene_budget_inr": 0,
            }
        scene_wise_map[sc_num]["costumes"].append(entry)
        scene_wise_map[sc_num]["scene_budget_inr"] += entry["estimated_cost_inr"]

    scene_wise_breakdown = list(scene_wise_map.values())

    # Character-wise grouping & continuity
    char_wise_map: dict[str, dict] = {}
    for entry in all_entries:
        key = normalize_character_name(entry["character_name"]) or entry["character_name"].lower()
        if key not in char_wise_map:
            char_wise_map[key] = {
                "character_id": entry["character_id"],
                "character_name": entry["character_name"],
                "appearances": [],
                "total_estimated_cost_inr": 0,
                "change_count": 0,
            }
        cw = char_wise_map[key]
        cw["appearances"].append(entry)
        cw["total_estimated_cost_inr"] += entry["estimated_cost_inr"]
        chg_low = entry["costume_changes"].lower()
        if "no change" not in chg_low and "same" not in chg_low and "initial" not in chg_low:
            cw["change_count"] += 1

    character_wise_breakdown = list(char_wise_map.values())

    continuity_report = [
        {
            "character_name": cw["character_name"],
            "character_id": cw["character_id"],
            "scenes_covered": [a["scene_number"] for a in cw["appearances"]],
            "total_changes": cw["change_count"],
            "notes": "; ".join(
                f"SC{a['scene_number']}: {a['continuity_notes']}" for a in cw["appearances"]
            ),
        }
        for cw in character_wise_breakdown
    ]

    change_summary = [
        {
            "scene_number": e["scene_number"],
            "character_name": e["character_name"],
            "costume_changes": e["costume_changes"],
            "condition": e["costume_condition"],
        }
        for e in all_entries
    ]

    total_budget_inr = sum(e["estimated_cost_inr"] for e in all_entries)

    return {
        "model": resolved_model,
        "currency": "INR",
        "total_scenes_analyzed": len(scenes),
        "overall_summary": " ".join(summaries)
        or f"Planned {len(all_entries)} character costume looks across {len(scenes)} scenes.",
        "scene_wise_breakdown": scene_wise_breakdown,
        "character_wise_breakdown": character_wise_breakdown,
        "continuity_report": continuity_report,
        "costume_change_summary": change_summary,
        "total_estimated_budget_inr": total_budget_inr,
        "low_budget_alternatives": alternatives,
        "production_recommendations": recommendations,
        "budget_disclaimer": COSTUME_BUDGET_DISCLAIMER,
    }
