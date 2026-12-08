import json
import re
from app.config import Config
from app.services.groq_service import get_groq_client

MAX_RELATIONSHIP_TOKENS = 800
MAX_SCREENPLAY_SCENES = 12
BATCH_SCENE_SIZE = 6

VALID_STATUSES = {"positive", "negative", "complicated", "neutral", "changing"}
VALID_CONFIDENCES = {"Low", "Medium", "High"}

DIRECTIONAL_KEYWORDS = (
    "mentor",
    "teacher",
    "student",
    "boss",
    "employer",
    "parent",
    "leader",
    "subordinate",
)

SPEAKER_SUFFIX_RE = re.compile(r"\s*\([^)]*\)\s*$")


class RelationshipValidationError(ValueError):
    """Raised when screenplay input violates Character Relationship Map limits."""


class RelationshipOutputError(ValueError):
    """Raised when AI output is malformed or missing required structure."""


def normalize_character_name(name: str) -> str:
    cleaned = SPEAKER_SUFFIX_RE.sub("", str(name or "").strip())
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def _format_scene_compact(scene: dict, idx: int, max_chars: int = 550) -> str:
    num = scene.get("number") or idx
    heading = str(scene.get("heading") or f"SCENE {num}").strip()
    desc = str(scene.get("description") or scene.get("summary") or "").strip()
    lines = [f"Scene {num} ({scene.get('id') or f'sc-{idx}'}): {heading}"]
    if desc:
        lines.append(f"Summary: {desc}")

    blocks = scene.get("blocks") or []
    if isinstance(blocks, list) and blocks:
        blk_parts = []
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
                spk = current_speaker or "Unknown Speaker"
                blk_parts.append(f"{spk}: \"{b_text}\"")
            elif b_type == "action":
                blk_parts.append(f"[ACTION] {b_text}")
        if blk_parts:
            lines.append(" | ".join(blk_parts))

    joined = "\n".join(lines)
    if len(joined) > max_chars:
        return joined[: max_chars - 3].rstrip() + "..."
    return joined


def _parse_json_object(raw_content: str) -> dict:
    if not raw_content or not raw_content.strip():
        raise RelationshipOutputError("Groq returned an empty relationship analysis response.")
    try:
        parsed = json.loads(raw_content.strip())
    except json.JSONDecodeError as exc:
        raise RelationshipOutputError("Groq returned malformed JSON for relationship analysis.") from exc
    if not isinstance(parsed, dict):
        raise RelationshipOutputError("Groq relationship response must be a JSON object.")
    return parsed


def _clamp_strength(val) -> int:
    try:
        num = int(round(float(val)))
        return max(1, min(10, num))
    except (TypeError, ValueError):
        return 5


def _normalize_status(val) -> str:
    cleaned = str(val or "").strip().lower()
    if cleaned in VALID_STATUSES:
        return cleaned
    return "neutral"


def _normalize_confidence(val) -> str:
    cleaned = str(val or "").strip().capitalize()
    if cleaned in VALID_CONFIDENCES:
        return cleaned
    return "Medium"


def _is_directional(rel_type: str) -> bool:
    low = rel_type.lower()
    return any(kw in low for kw in DIRECTIONAL_KEYWORDS)


def _merge_str_lists(a: list[str], b: list[str]) -> list[str]:
    out = []
    for item in (a or []) + (b or []):
        s = str(item or "").strip()
        if s and s not in out:
            out.append(s)
    return out


def _build_character_roster(characters: list[dict] | None) -> tuple[dict[str, dict], list[dict]]:
    lookup = {}
    roster = []
    for ch in characters or []:
        if not isinstance(ch, dict):
            continue
        name = str(ch.get("name") or "").strip()
        if not name:
            continue
        norm = normalize_character_name(name)
        desc = str(ch.get("backstory") or ch.get("motivation") or ch.get("appearance") or "").strip()
        entry = {
            "character_id": ch.get("id"),
            "name": name,
            "role": str(ch.get("role") or "Supporting").strip(),
            "description": desc,
            "is_known_character": True,
        }
        if norm and norm not in lookup:
            lookup[norm] = entry
            roster.append(entry)
    return lookup, roster


def _analyze_scene_batch(
    batch_scenes: list[dict],
    *,
    start_index: int,
    char_lookup: dict[str, dict],
    project_context: dict | None,
    api_key: str,
    model: str,
) -> tuple[list[dict], str]:
    client = get_groq_client(api_key)
    known_names = ", ".join(c["name"] for c in char_lookup.values()) or "Infer from script"
    per_scene = max(240, min(600, 2400 // max(1, len(batch_scenes))))
    scene_texts = [
        _format_scene_compact(sc, start_index + i, max_chars=per_scene)
        for i, sc in enumerate(batch_scenes)
    ]

    system_prompt = (
        "You are a script analyst mapping character relationships from screenplay evidence ONLY. "
        "Rules: (1) Only report relationships directly supported by dialogue or action; "
        "(2) Do not invent romance, family ties, or relationships just because characters share a scene; "
        "(3) If evidence is uncertain, set status='neutral' and confidence='Low'; "
        "(4) Preserve direction for asymmetric ties like mentor/student. "
        "Allowed statuses: positive, negative, complicated, neutral, changing. "
        "Allowed confidence: Low, Medium, High. Strength: integer 1-10. "
        "Respond ONLY with valid JSON:\n"
        "{\n"
        '  "network_summary": "string",\n'
        '  "relationships": [\n'
        "    {\n"
        '      "character_a": "string",\n'
        '      "character_b": "string",\n'
        '      "relationship_type": "string",\n'
        '      "description": "string",\n'
        '      "strength": 7,\n'
        '      "status": "positive|negative|complicated|neutral|changing",\n'
        '      "evidence": "string",\n'
        '      "scene_references": ["Scene 1"],\n'
        '      "emotional_dynamics": "string",\n'
        '      "confidence": "Low|Medium|High",\n'
        '      "development": "string"\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    ctx = project_context or {}
    user_prompt = (
        f"Project: {ctx.get('title', 'Untitled')} | Genre: {ctx.get('genre', 'Drama')} | "
        f"Screenplay: {ctx.get('screenplayTitle', 'Draft')}\n"
        f"Known Project Characters: {known_names}\n\n"
        + "\n---\n".join(scene_texts)
    )

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.25,
        max_tokens=MAX_RELATIONSHIP_TOKENS,
        response_format={"type": "json_object"},
    )

    parsed = _parse_json_object((completion.choices[0].message.content or "").strip())
    raw_rels = parsed.get("relationships")
    if not isinstance(raw_rels, list):
        raise RelationshipOutputError("Groq response missing 'relationships' array.")

    normalized_rels = []
    for item in raw_rels:
        if not isinstance(item, dict):
            continue
        raw_a = str(item.get("character_a") or "").strip()
        raw_b = str(item.get("character_b") or "").strip()
        if not raw_a or not raw_b:
            continue
        norm_a = normalize_character_name(raw_a)
        norm_b = normalize_character_name(raw_b)
        if not norm_a or not norm_b or norm_a == norm_b:
            continue

        match_a = char_lookup.get(norm_a)
        match_b = char_lookup.get(norm_b)

        rel_type = str(item.get("relationship_type") or "Acquaintance").strip()
        refs = [
            str(r).strip()
            for r in (item.get("scene_references") or [])
            if str(r).strip()
        ]

        normalized_rels.append(
            {
                "character_a_id": match_a["character_id"] if match_a else None,
                "character_a_name": match_a["name"] if match_a else raw_a,
                "character_b_id": match_b["character_id"] if match_b else None,
                "character_b_name": match_b["name"] if match_b else raw_b,
                "relationship_type": rel_type,
                "description": str(item.get("description") or "").strip()
                or "Observed interaction in screenplay.",
                "strength": _clamp_strength(item.get("strength")),
                "status": _normalize_status(item.get("status")),
                "evidence": str(item.get("evidence") or "").strip()
                or "Supported by screenplay dialogue and action.",
                "scene_references": refs,
                "emotional_dynamics": str(item.get("emotional_dynamics") or "").strip()
                or "Interpersonal tension and shared narrative stakes.",
                "confidence": _normalize_confidence(item.get("confidence")),
                "development": str(item.get("development") or "").strip()
                or "Maintained across observed scenes.",
                "is_directional": _is_directional(rel_type),
            }
        )

    summary = str(parsed.get("network_summary") or "").strip()
    return normalized_rels, summary


def analyze_character_relationships(
    scenes: list[dict],
    characters: list[dict] | None = None,
    project_context: dict | None = None,
    *,
    api_key: str | None = None,
    model: str | None = None,
) -> dict:
    """Analyze screenplay scenes and characters to build a deduplicated relationship network."""
    if not isinstance(scenes, list) or not scenes:
        raise RelationshipValidationError("At least one screenplay scene is required.")
    if len(scenes) > MAX_SCREENPLAY_SCENES:
        raise RelationshipValidationError(
            f"Screenplay has {len(scenes)} scenes, exceeding the {MAX_SCREENPLAY_SCENES}-scene "
            "limit for relationship mapping."
        )

    resolved_key = api_key if api_key is not None else Config.GROQ_API_KEY
    resolved_model = model or Config.GROQ_MODEL

    char_lookup, base_roster = _build_character_roster(characters)

    all_raw_rels = []
    summaries = []
    for start in range(0, len(scenes), BATCH_SCENE_SIZE):
        batch = scenes[start : start + BATCH_SCENE_SIZE]
        batch_rels, batch_summary = _analyze_scene_batch(
            batch,
            start_index=start + 1,
            char_lookup=char_lookup,
            project_context=project_context,
            api_key=resolved_key,
            model=resolved_model,
        )
        all_raw_rels.extend(batch_rels)
        if batch_summary:
            summaries.append(batch_summary)

    # Deduplicate (preserving direction when meaningful)
    deduped: dict[tuple, dict] = {}
    for rel in all_raw_rels:
        key_a = normalize_character_name(rel["character_a_name"])
        key_b = normalize_character_name(rel["character_b_name"])
        r_type_key = rel["relationship_type"].lower()
        if rel["is_directional"]:
            dedup_key = (key_a, key_b, r_type_key)
        else:
            pair = tuple(sorted([key_a, key_b]))
            dedup_key = (pair[0], pair[1], r_type_key)

        if dedup_key not in deduped:
            deduped[dedup_key] = dict(rel)
        else:
            existing = deduped[dedup_key]
            existing["strength"] = max(existing["strength"], rel["strength"])
            existing["scene_references"] = _merge_str_lists(
                existing["scene_references"], rel["scene_references"]
            )
            if rel["evidence"] and rel["evidence"] not in existing["evidence"]:
                existing["evidence"] = f"{existing['evidence']} | {rel['evidence']}"
            if rel["development"] and rel["development"] not in existing["development"]:
                existing["development"] = f"{existing['development']} -> {rel['development']}"
            if rel["status"] == "changing":
                existing["status"] = "changing"

    relationships = []
    for idx, rel in enumerate(deduped.values(), start=1):
        rel["id"] = f"rel-{idx}"
        relationships.append(rel)

    # Build complete character node list (existing roster + any unmatched characters found in edges)
    node_map: dict[str, dict] = {}
    for c in base_roster:
        node_map[normalize_character_name(c["name"])] = dict(c)

    for rel in relationships:
        for side_id, side_name in [
            (rel["character_a_id"], rel["character_a_name"]),
            (rel["character_b_id"], rel["character_b_name"]),
        ]:
            norm = normalize_character_name(side_name)
            if norm not in node_map:
                node_map[norm] = {
                    "character_id": side_id,
                    "name": side_name,
                    "role": "Unmatched / Mentioned",
                    "description": "Identified from screenplay scenes/dialogue.",
                    "is_known_character": False,
                }

    nodes = []
    for idx, node in enumerate(node_map.values(), start=1):
        node["node_id"] = f"char-{idx}"
        nodes.append(node)

    # Compute deterministic summary statistics from actual relationships
    type_dist: dict[str, int] = {}
    status_counts = {s: 0 for s in VALID_STATUSES}
    rivalries = []
    alliances = []
    romantic_and_family = []
    changing_relationships = []

    for rel in relationships:
        t = rel["relationship_type"]
        type_dist[t] = type_dist.get(t, 0) + 1
        st = rel["status"]
        status_counts[st] = status_counts.get(st, 0) + 1

        low_t = t.lower()
        pair_label = f"{rel['character_a_name']} ↔ {rel['character_b_name']} ({t})"
        if any(k in low_t for k in ("rival", "enemy", "enmity", "conflict", "adversary")) or st == "negative":
            rivalries.append(pair_label)
        if any(k in low_t for k in ("ally", "alliance", "friend", "partner", "mentor")):
            alliances.append(pair_label)
        if any(k in low_t for k in ("roman", "love", "spouse", "family", "sibling", "parent", "child")):
            romantic_and_family.append(pair_label)
        if st == "changing":
            changing_relationships.append(pair_label)

    network_summary = (
        " ".join(summaries)
        if summaries
        else f"Identified {len(relationships)} evidence-backed relationships across {len(nodes)} characters."
    )

    return {
        "model": resolved_model,
        "total_scenes_analyzed": len(scenes),
        "network_summary": network_summary,
        "characters": nodes,
        "relationships": relationships,
        "summary": {
            "total_characters": len(nodes),
            "total_relationships": len(relationships),
            "type_distribution": type_dist,
            "status_counts": status_counts,
            "important_rivalries": rivalries,
            "important_alliances": alliances,
            "romantic_and_family": romantic_and_family,
            "changing_relationships": changing_relationships,
        },
    }
