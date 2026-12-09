import json
import re
from groq import BadRequestError
from app.config import Config
from app.services.groq_service import get_groq_client

MAX_PROP_TOKENS = 800
MAX_SCREENPLAY_SCENES = 12
BATCH_SCENE_SIZE = 1

VALID_CLASSIFICATIONS = {
    "hand_prop",
    "set_dressing",
    "background_prop",
    "special_prop",
    "consumable",
}
VALID_IMPORTANCE = {"essential", "important", "optional"}
VALID_SOURCE_BASIS = {"explicit", "inferred", "optional_suggestion"}

PROP_BUDGET_DISCLAIMER = (
    "Indicative AI-generated prop planning estimates in INR only — not actual rental, "
    "fabrication, or art-department vendor quotations."
)

SPEAKER_SUFFIX_RE = re.compile(r"\s*\([^)]*\)\s*$")


class PropValidationError(ValueError):
    """Raised when screenplay input violates Prop Manager limits."""


class PropOutputError(ValueError):
    """Raised when AI output is malformed or missing required structure."""


def normalize_name(name: str) -> str:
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


def _parse_positive_qty(val) -> int:
    try:
        q = int(round(float(val)))
        return max(1, q)
    except (TypeError, ValueError):
        return 1


def _normalize_str_list(val) -> list[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str) and val.strip():
        return [x.strip() for x in val.split(",") if x.strip()]
    return []


def _parse_json_object(raw_content: str) -> dict:
    if not raw_content or not raw_content.strip():
        raise PropOutputError("Groq returned an empty prop analysis response.")
    try:
        parsed = json.loads(raw_content.strip())
    except json.JSONDecodeError as exc:
        raise PropOutputError("Groq returned malformed JSON for prop analysis.") from exc
    if not isinstance(parsed, dict):
        raise PropOutputError("Groq prop response must be a JSON object.")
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
    if isinstance(sa, dict) and sa.get("props"):
        lines.append(f"Existing Scene Props Hint: {sa.get('props')}")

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


def _analyze_prop_batch(
    batch_scenes: list[dict],
    *,
    start_index: int,
    char_lookup: dict[str, dict],
    scene_analysis_map: dict[str, dict],
    project_context: dict | None,
    api_key: str,
    model: str,
) -> tuple[list[dict], dict]:
    client = get_groq_client(api_key)
    known_chars = ", ".join(c["name"] for c in char_lookup.values()) or "Infer from script"
    per_scene = max(240, min(580, 2200 // max(1, len(batch_scenes))))
    scene_texts = [
        _format_scene_compact(sc, start_index + i, scene_analysis_map, max_chars=per_scene)
        for i, sc in enumerate(batch_scenes)
    ]

    system_prompt = (
        "You are a film property master. Identify props needed for EVERY relevant scene. "
        "Distinguish source_basis: 'explicit' (directly named in script), 'inferred' (implied by setting), "
        "or 'optional_suggestion'. "
        "prop_classification: hand_prop|set_dressing|background_prop|special_prop|consumable. "
        "importance: essential|important|optional. Estimate realistic INR cost. "
        "Keep every field concise (1 short phrase or sentence) so the JSON fits within token limits. "
        "Respond ONLY with valid JSON:\n"
        "{\n"
        '  "overall_summary": "string",\n'
        '  "low_budget_alternatives": ["string"],\n'
        '  "production_recommendations": ["string"],\n'
        '  "props": [\n'
        "    {\n"
        '      "scene_number": "1",\n'
        '      "scene_heading": "string",\n'
        '      "prop_name": "string",\n'
        '      "prop_category": "string",\n'
        '      "description": "string",\n'
        '      "quantity": 1,\n'
        '      "character_using": "string",\n'
        '      "prop_classification": "hand_prop|set_dressing|background_prop|special_prop|consumable",\n'
        '      "importance": "essential|important|optional",\n'
        '      "source_basis": "explicit|inferred|optional_suggestion",\n'
        '      "is_reusable": true,\n'
        '      "estimated_cost_inr": 1500,\n'
        '      "acquisition_recommendation": "purchase|rental|existing_inventory|fabrication",\n'
        '      "safety_notes": "string",\n'
        '      "evidence": "string"\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    ctx = project_context or {}
    user_prompt = (
        f"Project: {ctx.get('title', 'Untitled')} | Genre: {ctx.get('genre', 'Drama')}\n"
        f"Characters: {known_chars}\n\n"
        + "\n---\n".join(scene_texts)
    )

    create_kwargs = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.25,
        "max_tokens": MAX_PROP_TOKENS,
        "response_format": {"type": "json_object"},
    }
    if "gpt-oss" in model.lower():
        create_kwargs["reasoning_format"] = "parsed"

    try:
        completion = client.chat.completions.create(**create_kwargs)
    except BadRequestError as exc:
        err_text = str(exc).lower()
        if not any(k in err_text for k in ("json_validate_failed", "response_format")):
            raise
        create_kwargs.pop("response_format", None)
        create_kwargs.pop("reasoning_format", None)
        completion = client.chat.completions.create(**create_kwargs)

    parsed = _parse_json_object((completion.choices[0].message.content or "").strip())
    raw_props = parsed.get("props")
    if not isinstance(raw_props, list):
        raise PropOutputError("Groq response missing 'props' array.")

    normalized = []
    for item in raw_props:
        if not isinstance(item, dict):
            continue
        prop_name = str(item.get("prop_name") or "").strip()
        if not prop_name:
            continue

        raw_char = str(item.get("character_using") or "Set / Environment").strip()
        matched = char_lookup.get(normalize_name(raw_char))

        cls_val = str(item.get("prop_classification") or "hand_prop").strip().lower()
        if cls_val not in VALID_CLASSIFICATIONS:
            cls_val = "hand_prop"

        imp_val = str(item.get("importance") or "important").strip().lower()
        if imp_val not in VALID_IMPORTANCE:
            imp_val = "important"

        basis_val = str(item.get("source_basis") or "inferred").strip().lower()
        if basis_val not in VALID_SOURCE_BASIS:
            basis_val = "inferred"

        is_reusable = item.get("is_reusable")
        if not isinstance(is_reusable, bool):
            is_reusable = cls_val != "consumable"

        sc_num = str(item.get("scene_number") or start_index).strip()
        normalized.append(
            {
                "scene_number": sc_num,
                "scene_heading": str(item.get("scene_heading") or f"SCENE {sc_num}").strip(),
                "prop_name": prop_name,
                "prop_category": str(item.get("prop_category") or "General").strip(),
                "description": str(item.get("description") or prop_name).strip(),
                "quantity": _parse_positive_qty(item.get("quantity")),
                "character_using": matched["name"] if matched else raw_char,
                "character_id": matched["id"] if matched else None,
                "prop_classification": cls_val,
                "importance": imp_val,
                "source_basis": basis_val,
                "is_reusable": is_reusable,
                "other_scenes": [],
                "estimated_cost_inr": _parse_non_negative_inr(item.get("estimated_cost_inr")),
                "acquisition_recommendation": str(
                    item.get("acquisition_recommendation") or "purchase"
                ).strip(),
                "safety_notes": str(item.get("safety_notes") or "Standard set handling").strip(),
                "evidence": str(item.get("evidence") or "Inferred from scene context.").strip(),
            }
        )

    meta = {
        "summary": str(parsed.get("overall_summary") or "").strip(),
        "low_budget_alternatives": _normalize_str_list(parsed.get("low_budget_alternatives")),
        "production_recommendations": _normalize_str_list(parsed.get("production_recommendations")),
    }
    return normalized, meta


def analyze_props(
    scenes: list[dict],
    characters: list[dict] | None = None,
    scene_analyses: list[dict] | None = None,
    project_context: dict | None = None,
    *,
    api_key: str | None = None,
    model: str | None = None,
) -> dict:
    """Analyze screenplay scenes & consolidate reusable production prop inventory in INR."""
    if not isinstance(scenes, list) or not scenes:
        raise PropValidationError("At least one screenplay scene is required.")
    if len(scenes) > MAX_SCREENPLAY_SCENES:
        raise PropValidationError(
            f"Screenplay has {len(scenes)} scenes, exceeding the {MAX_SCREENPLAY_SCENES}-scene "
            "limit for prop management."
        )

    resolved_key = api_key if api_key is not None else Config.GROQ_API_KEY
    resolved_model = model or Config.GROQ_MODEL

    char_lookup: dict[str, dict] = {}
    for ch in characters or []:
        if not isinstance(ch, dict):
            continue
        norm = normalize_name(ch.get("name") or "")
        if norm and norm not in char_lookup:
            char_lookup[norm] = ch

    sa_map: dict[str, dict] = {}
    for sa in scene_analyses or []:
        if isinstance(sa, dict) and sa.get("sceneId"):
            sa_map[str(sa["sceneId"])] = sa.get("analysis") or {}

    all_props = []
    summaries = []
    alternatives = []
    recommendations = []

    for start in range(0, len(scenes), BATCH_SCENE_SIZE):
        batch = scenes[start : start + BATCH_SCENE_SIZE]
        batch_props, meta = _analyze_prop_batch(
            batch,
            start_index=start + 1,
            char_lookup=char_lookup,
            scene_analysis_map=sa_map,
            project_context=project_context,
            api_key=resolved_key,
            model=resolved_model,
        )
        all_props.extend(batch_props)
        if meta["summary"]:
            summaries.append(meta["summary"])
        for alt in meta["low_budget_alternatives"]:
            if alt not in alternatives:
                alternatives.append(alt)
        for rec in meta["production_recommendations"]:
            if rec not in recommendations:
                recommendations.append(rec)

    # Consolidate reusable inventory (only merge matching normalized name + category when reusable)
    inventory_map: dict[tuple, dict] = {}
    for idx, prop in enumerate(all_props, start=1):
        if prop["is_reusable"]:
            inv_key = (
                "reusable",
                normalize_name(prop["prop_name"]),
                normalize_name(prop["prop_category"]),
            )
        else:
            inv_key = ("single", idx, prop["scene_number"], normalize_name(prop["prop_name"]))

        if inv_key not in inventory_map:
            inventory_map[inv_key] = {
                "prop_name": prop["prop_name"],
                "prop_category": prop["prop_category"],
                "description": prop["description"],
                "prop_classification": prop["prop_classification"],
                "importance": prop["importance"],
                "source_basis": prop["source_basis"],
                "is_reusable": prop["is_reusable"],
                "required_quantity": prop["quantity"],
                "scene_references": [prop["scene_number"]],
                "characters_using": [prop["character_using"]],
                "estimated_cost_inr": prop["estimated_cost_inr"],
                "acquisition_recommendation": prop["acquisition_recommendation"],
            }
        else:
            inv = inventory_map[inv_key]
            inv["required_quantity"] = max(inv["required_quantity"], prop["quantity"])
            if prop["scene_number"] not in inv["scene_references"]:
                inv["scene_references"].append(prop["scene_number"])
            if prop["character_using"] not in inv["characters_using"]:
                inv["characters_using"].append(prop["character_using"])
            inv["estimated_cost_inr"] = max(inv["estimated_cost_inr"], prop["estimated_cost_inr"])

    reusable_inventory = list(inventory_map.values())

    # Populate other_scenes on each scene-level prop record
    for prop in all_props:
        if prop["is_reusable"]:
            inv_key = (
                "reusable",
                normalize_name(prop["prop_name"]),
                normalize_name(prop["prop_category"]),
            )
            refs = inventory_map[inv_key]["scene_references"]
            prop["other_scenes"] = [s for s in refs if s != prop["scene_number"]]

    # Order-preserving scene-wise grouping
    scene_wise_map: dict[str, dict] = {}
    for idx, sc in enumerate(scenes, start=1):
        sc_num = str(sc.get("number") or idx).strip()
        sc_head = str(sc.get("heading") or f"SCENE {sc_num}").strip()
        scene_wise_map[sc_num] = {
            "scene_number": sc_num,
            "scene_heading": sc_head,
            "props": [],
        }
    for prop in all_props:
        sc_num = prop["scene_number"]
        if sc_num not in scene_wise_map:
            scene_wise_map[sc_num] = {
                "scene_number": sc_num,
                "scene_heading": prop["scene_heading"],
                "props": [],
            }
        scene_wise_map[sc_num]["props"].append(prop)
    scene_wise_props = list(scene_wise_map.values())

    # Character-wise prop usage
    char_usage_map: dict[str, dict] = {}
    for prop in all_props:
        key = normalize_name(prop["character_using"]) or prop["character_using"].lower()
        if key not in char_usage_map:
            char_usage_map[key] = {
                "character_id": prop["character_id"],
                "character_name": prop["character_using"],
                "props": [],
            }
        char_usage_map[key]["props"].append(
            {
                "scene_number": prop["scene_number"],
                "prop_name": prop["prop_name"],
                "quantity": prop["quantity"],
                "importance": prop["importance"],
            }
        )
    character_wise_usage = list(char_usage_map.values())

    essential_vs_optional = {
        "essential": [inv["prop_name"] for inv in reusable_inventory if inv["importance"] == "essential"],
        "important": [inv["prop_name"] for inv in reusable_inventory if inv["importance"] == "important"],
        "optional": [inv["prop_name"] for inv in reusable_inventory if inv["importance"] == "optional"],
    }

    total_budget_inr = sum(inv["estimated_cost_inr"] for inv in reusable_inventory)

    return {
        "model": resolved_model,
        "currency": "INR",
        "total_scenes_analyzed": len(scenes),
        "total_scene_prop_entries": len(all_props),
        "total_unique_inventory_items": len(reusable_inventory),
        "overall_summary": " ".join(summaries)
        or f"Identified {len(reusable_inventory)} consolidated prop items across {len(scenes)} scenes.",
        "scene_wise_props": scene_wise_props,
        "character_wise_usage": character_wise_usage,
        "reusable_inventory": reusable_inventory,
        "essential_vs_optional": essential_vs_optional,
        "total_estimated_budget_inr": total_budget_inr,
        "low_budget_alternatives": alternatives,
        "production_recommendations": recommendations,
        "budget_disclaimer": PROP_BUDGET_DISCLAIMER,
    }
