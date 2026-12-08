import json
from app.config import Config
from app.services.groq_service import get_groq_client

MAX_DIRECTOR_TOKENS = 2500

SCENE_FIELDS = (
    "scene_summary",
    "scene_mood",
    "camera_angles",
    "camera_movements",
    "shot_types_and_sizes",
    "lighting_setup",
    "lighting_mood",
    "background_music",
    "sound_design",
    "composition_and_framing",
    "visual_storytelling",
    "directors_notes",
)


def _format_scene_text(scene: dict, idx: int = 1, max_chars: int = 900) -> str:
    """Serialize a screenplay scene compactly for prompt efficiency."""
    number = scene.get("number") or idx
    heading = (scene.get("heading") or f"SCENE {number}").strip()
    desc = (scene.get("description") or scene.get("summary") or "").strip()
    lines = [f"Scene {number}: {heading}"]
    if desc:
        lines.append(f"Summary: {desc}")

    blocks = scene.get("blocks") or []
    if isinstance(blocks, list) and blocks:
        block_parts = []
        for blk in blocks:
            if not isinstance(blk, dict):
                continue
            b_type = (blk.get("type") or "action").strip().upper()
            b_text = (blk.get("text") or "").strip()
            if b_text:
                block_parts.append(f"[{b_type}] {b_text}")
        if block_parts:
            lines.append("Content: " + " | ".join(block_parts))
    elif scene.get("action"):
        lines.append(f"Action: {str(scene.get('action')).strip()}")

    joined = "\n".join(lines)
    if len(joined) > max_chars:
        return joined[: max_chars - 3].rstrip() + "..."
    return joined


def _normalize_text_field(val, fallback: str = "") -> str:
    if isinstance(val, list):
        cleaned = [str(item).strip() for item in val if str(item).strip()]
        return "; ".join(cleaned) if cleaned else fallback
    if isinstance(val, dict):
        parts = [f"{k}: {v}" for k, v in val.items() if str(v).strip()]
        return "; ".join(parts) if parts else fallback
    text = str(val or "").strip()
    return text if text else fallback


def _normalize_scene_breakdown(
    raw_scene: dict | None,
    fallback_scene: dict,
    idx: int,
    *,
    continuity_fallback: dict | None = None,
) -> dict:
    """Normalize a single scene director breakdown, guaranteeing all 12 fields."""
    src = raw_scene if isinstance(raw_scene, dict) else {}
    cont = continuity_fallback or {}

    scene_id = str(src.get("scene_id") or fallback_scene.get("id") or f"sc-{idx}").strip()
    scene_number = str(src.get("scene_number") or fallback_scene.get("number") or idx).strip()
    scene_heading = str(
        src.get("scene_heading") or fallback_scene.get("heading") or f"SCENE {idx}"
    ).strip()

    defaults = {
        "scene_summary": (
            fallback_scene.get("description")
            or fallback_scene.get("summary")
            or f"Action and dramatic progression in {scene_heading}."
        ),
        "scene_mood": "Focused dramatic tension aligned with the scene's narrative stakes.",
        "camera_angles": cont.get("cinematography_style") or "Eye-level coverage with selective low/high emphasis for key beats.",
        "camera_movements": "Controlled push-in on emotional turns and motivated handheld or dolly tracking.",
        "shot_types_and_sizes": "Master wide to establish geography, medium two-shots for dialogue, close-ups for reactions.",
        "lighting_setup": cont.get("lighting_continuity") or "Motivated key light with soft fill and subtle rim separation.",
        "lighting_mood": "Naturalistic contrast supporting the scene's time of day and emotional tone.",
        "background_music": cont.get("music_and_sound_direction") or "Subtle atmospheric underscore swelling gently at turning points.",
        "sound_design": "Layered room tone/ambience, crisp foley, and clear dialogue presence.",
        "composition_and_framing": "Rule-of-thirds framing with foreground depth and clear eyelines.",
        "visual_storytelling": cont.get("overall_directorial_vision") or "Use blocking and spatial distance to reflect character dynamics.",
        "directors_notes": "Keep pacing tight on entrances/exits and prioritize authentic actor beats.",
    }

    normalized = {
        "scene_id": scene_id,
        "scene_number": scene_number,
        "scene_heading": scene_heading,
    }
    for field in SCENE_FIELDS:
        normalized[field] = _normalize_text_field(src.get(field), defaults[field])

    return normalized


def _parse_json_object(raw_content: str, error_label: str) -> dict:
    if not raw_content or not raw_content.strip():
        raise ValueError(f"Groq returned an empty {error_label} response.")
    try:
        parsed = json.loads(raw_content.strip())
    except json.JSONDecodeError as exc:
        raise ValueError(f"Groq returned an invalid JSON {error_label} format.") from exc
    if not isinstance(parsed, dict):
        raise ValueError(f"Groq {error_label} response must be a JSON object.")
    return parsed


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
    if project_context.get("visualStyle") or project_context.get("visual_style"):
        parts.append(
            f"Visual Style: {project_context.get('visualStyle') or project_context.get('visual_style')}"
        )
    if project_context.get("screenplayTitle"):
        parts.append(f"Screenplay: {project_context['screenplayTitle']}")
    return " | ".join(parts) if parts else "Project Context: General narrative film."


def analyze_individual_scene(
    scene_data: dict,
    project_context: dict | None = None,
    *,
    api_key: str | None = None,
    model: str | None = None,
) -> dict:
    """Generate a structured AI director breakdown for a single screenplay scene."""
    if not isinstance(scene_data, dict) or not scene_data:
        raise ValueError("Valid scene data is required for individual scene direction.")

    resolved_key = api_key if api_key is not None else Config.GROQ_API_KEY
    resolved_model = model or Config.GROQ_MODEL
    client = get_groq_client(resolved_key)

    system_prompt = (
        "You are an experienced film director and cinematographer. "
        "Analyze the screenplay scene and provide practical, shoot-ready direction with brief explanations "
        "(not single-word labels). Respond ONLY with a valid JSON object using this exact schema:\n"
        "{\n"
        '  "scene_summary": "string",\n'
        '  "scene_mood": "string",\n'
        '  "camera_angles": "string",\n'
        '  "camera_movements": "string",\n'
        '  "shot_types_and_sizes": "string",\n'
        '  "lighting_setup": "string",\n'
        '  "lighting_mood": "string",\n'
        '  "background_music": "string",\n'
        '  "sound_design": "string",\n'
        '  "composition_and_framing": "string",\n'
        '  "visual_storytelling": "string",\n'
        '  "directors_notes": "string"\n'
        "}"
    )

    user_prompt = (
        f"{_format_project_context(project_context)}\n\n"
        f"{_format_scene_text(scene_data, idx=1, max_chars=1400)}\n\n"
        "Give concise, practical director recommendations for every field."
    )

    completion = client.chat.completions.create(
        model=resolved_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.35,
        max_tokens=MAX_DIRECTOR_TOKENS,
        response_format={"type": "json_object"},
    )

    raw_content = (completion.choices[0].message.content or "").strip()
    parsed = _parse_json_object(raw_content, "director scene analysis")
    normalized = _normalize_scene_breakdown(parsed, scene_data, 1)
    normalized["analysis_mode"] = "scene"
    normalized["model"] = resolved_model
    return normalized


def analyze_complete_screenplay(
    scenes: list[dict],
    project_context: dict | None = None,
    *,
    api_key: str | None = None,
    model: str | None = None,
) -> dict:
    """Generate a cohesive visual consistency guide and scene-by-scene director plan."""
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("At least one screenplay scene is required for complete screenplay direction.")

    resolved_key = api_key if api_key is not None else Config.GROQ_API_KEY
    resolved_model = model or Config.GROQ_MODEL
    client = get_groq_client(resolved_key)

    per_scene_budget = max(220, min(600, 2600 // max(1, len(scenes))))
    scene_blocks = [
        _format_scene_text(sc if isinstance(sc, dict) else {}, idx=i, max_chars=per_scene_budget)
        for i, sc in enumerate(scenes, start=1)
    ]

    system_prompt = (
        "You are a film director creating a unified directorial plan across all screenplay scenes. "
        "Maintain visual, lighting, and sonic continuity across scenes, and include an entry in "
        "'scene_by_scene_plan' for EVERY scene provided without omitting any scene. "
        "Respond ONLY with a valid JSON object using this exact schema:\n"
        "{\n"
        '  "overall_directorial_vision": "string",\n'
        '  "visual_consistency_guide": "string",\n'
        '  "color_palette": "string",\n'
        '  "cinematography_style": "string",\n'
        '  "lighting_continuity": "string",\n'
        '  "music_and_sound_direction": "string",\n'
        '  "scene_by_scene_plan": [\n'
        "    {\n"
        '      "scene_id": "string",\n'
        '      "scene_number": "string",\n'
        '      "scene_heading": "string",\n'
        '      "scene_summary": "string",\n'
        '      "scene_mood": "string",\n'
        '      "camera_angles": "string",\n'
        '      "camera_movements": "string",\n'
        '      "shot_types_and_sizes": "string",\n'
        '      "lighting_setup": "string",\n'
        '      "lighting_mood": "string",\n'
        '      "background_music": "string",\n'
        '      "sound_design": "string",\n'
        '      "composition_and_framing": "string",\n'
        '      "visual_storytelling": "string",\n'
        '      "directors_notes": "string"\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    user_prompt = (
        f"{_format_project_context(project_context)}\n"
        f"Total Scenes: {len(scenes)}\n\n"
        + "\n---\n".join(scene_blocks)
        + "\n\nKeep each recommendation practical and concise so all scenes fit cleanly."
    )

    completion = client.chat.completions.create(
        model=resolved_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.35,
        max_tokens=MAX_DIRECTOR_TOKENS,
        response_format={"type": "json_object"},
    )

    raw_content = (completion.choices[0].message.content or "").strip()
    parsed = _parse_json_object(raw_content, "director screenplay analysis")

    global_guide = {
        "overall_directorial_vision": _normalize_text_field(
            parsed.get("overall_directorial_vision"),
            "Cohesive character-driven visual storytelling across the entire narrative arc.",
        ),
        "visual_consistency_guide": _normalize_text_field(
            parsed.get("visual_consistency_guide"),
            "Maintain consistent lens language, framing discipline, and tonal progression across scenes.",
        ),
        "color_palette": _normalize_text_field(
            parsed.get("color_palette"),
            "Balanced cinematic palette anchored to scene time of day and emotional shifts.",
        ),
        "cinematography_style": _normalize_text_field(
            parsed.get("cinematography_style"),
            "Motivated camera placement with clean master-to-close-up coverage.",
        ),
        "lighting_continuity": _normalize_text_field(
            parsed.get("lighting_continuity"),
            "Consistent key-to-fill contrast ratios and motivated practical light sources.",
        ),
        "music_and_sound_direction": _normalize_text_field(
            parsed.get("music_and_sound_direction"),
            "Thematic musical motifs paired with grounded environmental soundscapes.",
        ),
    }

    raw_plan = parsed.get("scene_by_scene_plan")
    if not isinstance(raw_plan, list):
        raw_plan = []

    by_id = {}
    by_number = {}
    for item in raw_plan:
        if not isinstance(item, dict):
            continue
        if item.get("scene_id"):
            by_id[str(item["scene_id"]).strip()] = item
        if item.get("scene_number"):
            by_number[str(item["scene_number"]).strip()] = item

    normalized_plan = []
    for idx, sc in enumerate(scenes, start=1):
        sc_dict = sc if isinstance(sc, dict) else {}
        sc_id = str(sc_dict.get("id") or f"sc-{idx}").strip()
        sc_num = str(sc_dict.get("number") or idx).strip()

        matched = by_id.get(sc_id) or by_number.get(sc_num)
        if matched is None and idx - 1 < len(raw_plan) and isinstance(raw_plan[idx - 1], dict):
            matched = raw_plan[idx - 1]

        normalized_plan.append(
            _normalize_scene_breakdown(
                matched,
                sc_dict,
                idx,
                continuity_fallback=global_guide,
            )
        )

    return {
        "analysis_mode": "screenplay",
        "model": resolved_model,
        "total_scenes": len(normalized_plan),
        **global_guide,
        "scene_by_scene_plan": normalized_plan,
    }
