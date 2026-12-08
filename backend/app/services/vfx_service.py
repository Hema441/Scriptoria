import json
from app.services.groq_service import get_groq_client

VALID_VFX_MODES = {"screenplay", "video", "combined"}
VALID_VFX_STATUSES = {"required", "optional", "not_required", "uncertain"}
VALID_COMPLEXITIES = {"Low", "Medium", "High", "Complex"}
VALID_CONFIDENCES = {"Low", "Medium", "High"}

MAX_IMAGES_PER_REQUEST = 3
MAX_VFX_TOKENS = 800

VFX_BUDGET_DISCLAIMER = (
    "Indicative AI-generated planning figures in INR only — not actual studio or vendor "
    "quotations. Actual VFX costs depend on shot duration, vendor rates, and final edit."
)

VFX_CATEGORIES = [
    "CGI / 3D animation",
    "Green screen / chroma key",
    "Digital compositing",
    "Environment / set extension",
    "Wire / rig removal",
    "Crowd multiplication",
    "Digital de-aging",
    "Digital makeup",
    "Weather / atmospheric effects",
    "Fire / explosion enhancement",
    "Particles / simulation",
    "Object removal / replacement",
    "Screen replacement",
    "No VFX / practical production",
]


def _parse_numeric_budget(val) -> int:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return max(0, int(round(val)))
    if isinstance(val, str):
        digits = "".join(ch for ch in val if ch.isdigit())
        if digits:
            return int(digits)
    return 0


def _normalize_str_list(val) -> list[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str) and val.strip():
        return [val.strip()]
    return []


def _normalize_vfx_response(
    raw_content: str,
    *,
    mode: str,
    model: str,
    fallback_scenes: list[dict] | None = None,
) -> dict:
    """Parse and normalize Groq's VFX JSON response into a consistent structure."""
    if not raw_content or not raw_content.strip():
        raise ValueError("Groq returned an empty VFX analysis response.")

    try:
        parsed = json.loads(raw_content.strip())
    except json.JSONDecodeError as exc:
        raise ValueError("Groq returned an invalid JSON VFX analysis format.") from exc

    if not isinstance(parsed, dict):
        raise ValueError("Groq VFX response must be a JSON object.")

    raw_scenes = parsed.get("scenes")
    if not isinstance(raw_scenes, list):
        raw_scenes = []

    normalized_scenes = []
    for idx, sc in enumerate(raw_scenes, start=1):
        if not isinstance(sc, dict):
            continue

        fb = (
            fallback_scenes[idx - 1]
            if fallback_scenes and idx - 1 < len(fallback_scenes)
            else {}
        )

        vfx_status = str(sc.get("vfx_status") or "uncertain").strip().lower()
        if vfx_status not in VALID_VFX_STATUSES:
            vfx_status = "uncertain"

        vfx_required = sc.get("vfx_required")
        if not isinstance(vfx_required, bool):
            vfx_required = vfx_status in {"required", "optional"}

        complexity = str(sc.get("complexity") or "Low").strip().capitalize()
        if complexity not in VALID_COMPLEXITIES:
            complexity = "Low"

        confidence = str(sc.get("confidence") or "Medium").strip().capitalize()
        if confidence not in VALID_CONFIDENCES:
            confidence = "Medium"

        vfx_types = _normalize_str_list(sc.get("vfx_types"))
        if not vfx_types:
            vfx_types = (
                ["No VFX / practical production"] if not vfx_required else ["Digital compositing"]
            )

        budget_inr = _parse_numeric_budget(sc.get("estimated_budget_inr"))
        if not vfx_required and vfx_status == "not_required":
            budget_inr = 0

        normalized_scenes.append(
            {
                "scene_id": str(sc.get("scene_id") or fb.get("id") or f"sc-{idx}").strip(),
                "scene_number": str(sc.get("scene_number") or fb.get("number") or idx).strip(),
                "scene_heading": str(sc.get("scene_heading") or fb.get("heading") or f"SCENE {idx}").strip(),
                "vfx_required": vfx_required,
                "vfx_status": vfx_status,
                "vfx_types": vfx_types,
                "complexity": complexity,
                "reason": str(sc.get("reason") or "").strip(),
                "visual_evidence": str(sc.get("visual_evidence") or "").strip(),
                "evidence_timestamps": _normalize_str_list(sc.get("evidence_timestamps")),
                "confidence": confidence,
                "estimated_budget_inr": budget_inr,
                "budget_basis": str(sc.get("budget_basis") or "").strip(),
                "practical_alternatives": str(sc.get("practical_alternatives") or "").strip(),
                "recommendations": str(sc.get("recommendations") or "").strip(),
                "screenplay_video_comparison": str(
                    sc.get("screenplay_video_comparison") or ""
                ).strip(),
            }
        )

    total_budget_inr = sum(s["estimated_budget_inr"] for s in normalized_scenes)

    return {
        "analysis_mode": mode,
        "model": model,
        "currency": "INR",
        "overall_summary": str(parsed.get("overall_summary") or "").strip(),
        "total_scenes": len(normalized_scenes),
        "scenes": normalized_scenes,
        "estimated_total_budget_inr": total_budget_inr,
        "budget_disclaimer": VFX_BUDGET_DISCLAIMER,
    }


def _vfx_system_prompt(mode: str) -> str:
    categories_str = ", ".join(VFX_CATEGORIES)
    mode_guidance = {
        "screenplay": (
            "Analyze ONLY the screenplay scenes provided. Do not mark every dramatic or action "
            "scene as requiring VFX—evaluate whether practical effects or real-world shooting suffice."
        ),
        "video": (
            "Analyze ONLY the extracted still video frames and their timestamps. Clearly distinguish "
            "visible indicators (e.g., chroma-key edges, composited backgrounds, rig/wire cues, "
            "digital screen inserts) from confirmed production techniques. Never claim a VFX "
            "technique was definitely used solely because a still frame looks artificial."
        ),
        "combined": (
            "Compare screenplay-required effects against visible evidence in the extracted video frames. "
            "Identify: (1) likely screenplay-required VFX not yet visually confirmed, (2) possible "
            "visual effects seen in frames but not in the screenplay, and (3) scenes where practical "
            "shooting is sufficient. Explicitly note if scene-to-timestamp mapping is approximate."
        ),
    }[mode]

    return (
        "You are a senior VFX Supervisor and VFX Line Producer. "
        f"{mode_guidance}\n"
        f"Allowed vfx_types: {categories_str}.\n"
        "Respond ONLY with a valid JSON object using this exact schema:\n"
        "{\n"
        '  "overall_summary": "concise 2-3 sentence summary",\n'
        '  "scenes": [\n'
        "    {\n"
        '      "scene_id": "string",\n'
        '      "scene_number": "string",\n'
        '      "scene_heading": "string",\n'
        '      "vfx_required": true,\n'
        '      "vfx_status": "required | optional | not_required | uncertain",\n'
        '      "vfx_types": ["string"],\n'
        '      "complexity": "Low | Medium | High | Complex",\n'
        '      "reason": "concise technical justification",\n'
        '      "visual_evidence": "observed frame cues or empty if screenplay-only",\n'
        '      "evidence_timestamps": ["0.4s"],\n'
        '      "confidence": "Low | Medium | High",\n'
        '      "estimated_budget_inr": 25000,\n'
        '      "budget_basis": "conservative indie INR planning basis",\n'
        '      "practical_alternatives": "real-world / in-camera alternative",\n'
        '      "recommendations": "practical VFX prep/shooting advice",\n'
        '      "screenplay_video_comparison": "comparison note for combined mode"\n'
        "    }\n"
        "  ]\n"
        "}\n"
        "Keep text concise so the complete JSON fits cleanly within 800 tokens."
    )


def _format_scenes_for_prompt(scenes: list[dict], scene_analyses: list[dict] | None = None) -> str:
    analyses_map = {
        str(a.get("sceneId")): (a.get("analysis") or {})
        for a in (scene_analyses or [])
        if isinstance(a, dict)
    }
    lines = []
    for idx, sc in enumerate(scenes, start=1):
        sc_id = str(sc.get("id") or f"sc-{idx}")
        heading = str(sc.get("heading") or "").strip()
        desc = str(sc.get("description") or sc.get("summary") or "").strip()
        blocks_preview = " ".join(
            str(b.get("text") or "").strip()
            for b in (sc.get("blocks") or [])[:6]
            if isinstance(b, dict) and b.get("text")
        )[:320]
        sa = analyses_map.get(sc_id, {})
        prod_reqs = ", ".join(sa.get("productionRequirements") or [])
        lines.append(
            f"- scene_id={sc_id} | number={sc.get('number', idx)} | heading={heading}\n"
            f"  desc={desc}\n"
            f"  action={blocks_preview}\n"
            f"  scene_analysis_reqs={prod_reqs or 'None'}"
        )
    return "\n".join(lines)


def _validate_frames(frames: list[dict]) -> list[dict]:
    if not isinstance(frames, list) or len(frames) == 0:
        raise ValueError("At least one extracted video frame is required for visual analysis.")
    if len(frames) > MAX_IMAGES_PER_REQUEST:
        raise ValueError(
            f"At most {MAX_IMAGES_PER_REQUEST} frames can be analyzed in a single request."
        )
    cleaned = []
    for idx, f in enumerate(frames, start=1):
        if not isinstance(f, dict) or not str(f.get("dataUrl") or "").startswith("data:image/"):
            raise ValueError("Each frame must include a valid image dataUrl.")
        cleaned.append(
            {
                "index": f.get("index") or idx,
                "timestampSeconds": f.get("timestampSeconds", 0),
                "dataUrl": f["dataUrl"],
            }
        )
    return cleaned


def analyze_screenplay_vfx(
    api_key: str,
    model: str,
    *,
    scenes: list[dict],
    scene_analyses: list[dict] | None = None,
    screenplay_title: str = "",
) -> dict:
    """Analyze screenplay scenes for VFX requirements using Groq."""
    if not isinstance(scenes, list) or len(scenes) == 0:
        raise ValueError("At least one screenplay scene is required for VFX analysis.")

    client = get_groq_client(api_key)
    scenes_text = _format_scenes_for_prompt(scenes, scene_analyses)
    user_prompt = (
        f"Screenplay Title: {screenplay_title or 'Untitled'}\n"
        f"Mode: screenplay\n"
        f"Scenes:\n{scenes_text}\n\n"
        "Return the scene-wise VFX analysis in strict JSON."
    )

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": _vfx_system_prompt("screenplay")},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.35,
        max_tokens=MAX_VFX_TOKENS,
        response_format={"type": "json_object"},
    )
    raw = completion.choices[0].message.content or ""
    return _normalize_vfx_response(
        raw, mode="screenplay", model=model, fallback_scenes=scenes
    )


def analyze_video_vfx(
    api_key: str,
    model: str,
    *,
    frames: list[dict],
    video_metadata: dict | None = None,
    video_filename: str = "",
) -> dict:
    """Analyze up to 3 extracted video frames for VFX indicators using Groq multimodal."""
    valid_frames = _validate_frames(frames)
    client = get_groq_client(api_key)
    meta = video_metadata or {}

    frame_notes = "\n".join(
        f"- Frame {f['index']}: timestamp {f['timestampSeconds']}s"
        for f in valid_frames
    )
    user_text = (
        f"Video File: {video_filename or 'Uploaded Clip'}\n"
        f"Duration: {meta.get('duration_seconds', 'unknown')}s | "
        f"Resolution: {meta.get('width', '?')}x{meta.get('height', '?')} | "
        f"FPS: {meta.get('fps', '?')}\n"
        f"Extracted Keyframes:\n{frame_notes}\n\n"
        "Analyze these still frames for visible VFX indicators and return strict JSON."
    )

    content_parts = [{"type": "text", "text": user_text}]
    for f in valid_frames:
        content_parts.append({"type": "image_url", "image_url": {"url": f["dataUrl"]}})

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": _vfx_system_prompt("video")},
            {"role": "user", "content": content_parts},
        ],
        temperature=0.35,
        max_tokens=MAX_VFX_TOKENS,
        response_format={"type": "json_object"},
    )
    raw = completion.choices[0].message.content or ""
    return _normalize_vfx_response(raw, mode="video", model=model)


def analyze_combined_vfx(
    api_key: str,
    model: str,
    *,
    scenes: list[dict],
    frames: list[dict],
    scene_analyses: list[dict] | None = None,
    video_metadata: dict | None = None,
    mapping_note: str = "",
    screenplay_title: str = "",
) -> dict:
    """Compare screenplay scenes and extracted video frames using Groq multimodal."""
    if not isinstance(scenes, list) or len(scenes) == 0:
        raise ValueError("At least one screenplay scene is required for combined VFX analysis.")
    valid_frames = _validate_frames(frames)
    client = get_groq_client(api_key)
    meta = video_metadata or {}

    scenes_text = _format_scenes_for_prompt(scenes, scene_analyses)
    frame_notes = "\n".join(
        f"- Frame {f['index']}: timestamp {f['timestampSeconds']}s"
        for f in valid_frames
    )
    mapping_desc = (
        mapping_note.strip()
        if mapping_note and mapping_note.strip()
        else "Approximate sampling: frames were sampled evenly across the uploaded video (not exact scene timecodes)."
    )

    user_text = (
        f"Screenplay Title: {screenplay_title or 'Untitled'}\n"
        f"Video Duration: {meta.get('duration_seconds', 'unknown')}s\n"
        f"Scene-to-Video Mapping: {mapping_desc}\n"
        f"Extracted Keyframes:\n{frame_notes}\n\n"
        f"Screenplay Scenes:\n{scenes_text}\n\n"
        "Compare screenplay VFX needs with the video frames and return strict JSON."
    )

    content_parts = [{"type": "text", "text": user_text}]
    for f in valid_frames:
        content_parts.append({"type": "image_url", "image_url": {"url": f["dataUrl"]}})

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": _vfx_system_prompt("combined")},
            {"role": "user", "content": content_parts},
        ],
        temperature=0.35,
        max_tokens=MAX_VFX_TOKENS,
        response_format={"type": "json_object"},
    )
    raw = completion.choices[0].message.content or ""
    return _normalize_vfx_response(
        raw, mode="combined", model=model, fallback_scenes=scenes
    )


def analyze_vfx(
    api_key: str,
    model: str,
    *,
    mode: str,
    scenes: list[dict] | None = None,
    frames: list[dict] | None = None,
    scene_analyses: list[dict] | None = None,
    video_metadata: dict | None = None,
    video_filename: str = "",
    mapping_note: str = "",
    screenplay_title: str = "",
) -> dict:
    """Dispatch VFX analysis to screenplay, video, or combined mode."""
    clean_mode = (mode or "").strip().lower()
    if clean_mode not in VALID_VFX_MODES:
        raise ValueError("analysis_mode must be 'screenplay', 'video', or 'combined'.")

    if clean_mode == "screenplay":
        return analyze_screenplay_vfx(
            api_key,
            model,
            scenes=scenes or [],
            scene_analyses=scene_analyses,
            screenplay_title=screenplay_title,
        )
    if clean_mode == "video":
        return analyze_video_vfx(
            api_key,
            model,
            frames=frames or [],
            video_metadata=video_metadata,
            video_filename=video_filename,
        )
    return analyze_combined_vfx(
        api_key,
        model,
        scenes=scenes or [],
        frames=frames or [],
        scene_analyses=scene_analyses,
        video_metadata=video_metadata,
        mapping_note=mapping_note,
        screenplay_title=screenplay_title,
    )
