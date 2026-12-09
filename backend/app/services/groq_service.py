import json
import re
import time
from groq import BadRequestError, Groq, RateLimitError

PLACEHOLDER_KEYS = {"", "your_actual_groq_api_key", "your_groq_api_key_here"}


def _parse_retry_delay_seconds(exc: RateLimitError, default_seconds: float = 1.5) -> float:
    headers = getattr(getattr(exc, "response", None), "headers", None) or {}
    retry_after = headers.get("retry-after") or headers.get("x-ratelimit-reset-tokens") or ""
    raw = str(retry_after).strip().lower()
    if raw:
        m = re.match(r"^(\d+(?:\.\d+)?)\s*(ms|s|m)?$", raw)
        if m:
            val = float(m.group(1))
            unit = m.group(2) or "s"
            secs = val / 1000.0 if unit == "ms" else (val * 60.0 if unit == "m" else val)
            return max(0.5, min(5.0, secs))
    return default_seconds


def _create_chat_completion_with_retry(client: Groq, *, max_retries: int = 2, **kwargs):
    for attempt in range(max_retries + 1):
        try:
            return client.chat.completions.create(**kwargs)
        except RateLimitError as exc:
            if attempt >= max_retries:
                raise
            time.sleep(_parse_retry_delay_seconds(exc))


def get_groq_client(api_key: str) -> Groq:
    """Return an initialized Groq Cloud API client."""
    cleaned = (api_key or "").strip()
    if cleaned in PLACEHOLDER_KEYS:
        raise ValueError("GROQ_API_KEY is not configured on the server.")
    return Groq(api_key=cleaned)


FORMAT_GUIDELINES = {
    "feature film": (
        "FORMAT: Feature Film. Create a complete, full-length feature-film story with a strong "
        "beginning, escalating middle development, high-stakes climax, and satisfying resolution, "
        "structured cleanly for a feature-film screenplay."
    ),
    "short film": (
        "FORMAT: Short Film. Create a concise, tightly focused story built around ONE central "
        "conflict, a small manageable cast (2-3 characters), and minimal locations, building toward "
        "a sharp, memorable ending suited to a short runtime."
    ),
    "drama movie": (
        "FORMAT: Drama Movie. Focus deeply on character development, internal and interpersonal "
        "emotional conflicts, nuanced relationships, and a meaningful dramatic arc and resolution."
    ),
    "web series / pilot": (
        "FORMAT: Web Series / Pilot. Create an episodic pilot concept that establishes the "
        "overarching series premise, introduces the core recurring cast, tells a complete pilot "
        "episode storyline across acts, and ends with an engaging hook/cliffhanger that launches "
        "future episodes."
    ),
    "documentary": (
        "FORMAT: Documentary. Generate a documentary concept outlining the core subject, central "
        "theme, narrative approach, and proposed documentary scene/sequence structure. IMPORTANT: "
        "Do NOT invent real-world facts, real interviews, statistics, or fabricated evidence; "
        "clearly frame interview subjects, archival ideas, and scenes as proposed creative "
        "concepts rather than verified facts."
    ),
    "animation": (
        "FORMAT: Animation. Create an animation-friendly story emphasizing visual storytelling, "
        "expressive stylized characters, imaginative worlds and settings, and vivid, dynamic "
        "visual scene descriptions."
    ),
}


def _resolve_format_guideline(project_format: str) -> tuple[str, str]:
    cleaned = " ".join((project_format or "Feature Film").strip().split())
    lowered = cleaned.lower()
    if "short" in lowered:
        return cleaned, FORMAT_GUIDELINES["short film"]
    if "drama movie" in lowered:
        return cleaned, FORMAT_GUIDELINES["drama movie"]
    if "series" in lowered or "pilot" in lowered:
        return cleaned, FORMAT_GUIDELINES["web series / pilot"]
    if "documentary" in lowered or "doc" == lowered:
        return cleaned, FORMAT_GUIDELINES["documentary"]
    if "animat" in lowered:
        return cleaned, FORMAT_GUIDELINES["animation"]
    return cleaned or "Feature Film", FORMAT_GUIDELINES["feature film"]


def generate_story(
    api_key: str,
    model: str,
    *,
    premise: str,
    genre: str = "Drama",
    project_format: str = "Feature Film",
    tone: str = "Cinematic, Atmospheric",
    language: str = "English",
    structure: str = "Three-Act Structure",
    pacing: str = "Slow-Burn Suspense",
    themes: str = "",
    project_title: str = "",
) -> dict:
    """Generate a structured, format-aware, multilingual film story treatment using Groq."""
    client = get_groq_client(api_key)
    resolved_format, format_guideline = _resolve_format_guideline(project_format)
    target_language = (language or "English").strip() or "English"

    system_prompt = (
        "You are an acclaimed screenwriter and film development executive. "
        "Generate an original, coherent, cinematic story treatment tailored to "
        "the user's selected project format, genre, premise, and creative preferences. "
        "Respond ONLY with a valid JSON object using this exact schema:\n"
        "{\n"
        '  "title": "string",\n'
        '  "premise": "string",\n'
        '  "synopsis": "string",\n'
        '  "acts": {\n'
        '    "beginning": "string",\n'
        '    "middle": "string",\n'
        '    "ending": "string"\n'
        "  },\n"
        '  "plotPoints": ["string", "..."],\n'
        '  "centralConflict": "string",\n'
        '  "themes": ["string", "..."],\n'
        '  "characters": [\n'
        '    {"name": "string", "role": "string", "description": "string"}\n'
        "  ]\n"
        "}"
    )

    user_prompt = (
        f"Project Context Title: {project_title or 'Untitled Project'}\n"
        f"Output Language: {target_language}\n"
        f"CRITICAL LANGUAGE REQUIREMENT: Write ALL story content (title, premise, synopsis, "
        f"acts beginning/middle/ending, plotPoints, centralConflict, themes, character names/roles/descriptions) "
        f"entirely in {target_language} using natural, native {target_language} Unicode script "
        f"(keep JSON keys in English).\n"
        f"Primary Genre: {genre}\n"
        f"Project Format: {resolved_format}\n"
        f"{format_guideline}\n"
        f"Tone & Mood (blend ALL of these moods together): {tone}\n"
        f"Narrative Framework: {structure}\n"
        f"Pacing & Rhythm: {pacing}\n"
        f"Thematic Motifs: {themes or 'Let the premise guide the themes'}\n"
        f"Core Premise / Film Idea:\n{premise}\n\n"
        "Create a compelling, concise story strictly tailored to both the Primary Genre and "
        "Project Format above, with 4-5 distinct plot points and 3-4 well-defined characters. "
        "Keep descriptions vivid and concise."
    )

    completion = _create_chat_completion_with_retry(
        client,
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.8,
        max_tokens=2500,
        response_format={"type": "json_object"},
    )

    raw_content = (completion.choices[0].message.content or "").strip()
    if not raw_content:
        raise ValueError("Groq returned an empty response.")

    try:
        parsed = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        raise ValueError("Groq returned an invalid JSON story format.") from exc

    acts = parsed.get("acts") if isinstance(parsed.get("acts"), dict) else {}

    return {
        "title": str(parsed.get("title") or project_title or "Untitled Story").strip(),
        "premise": str(parsed.get("premise") or premise).strip(),
        "synopsis": str(parsed.get("synopsis") or "").strip(),
        "acts": {
            "beginning": str(acts.get("beginning") or "").strip(),
            "middle": str(acts.get("middle") or "").strip(),
            "ending": str(acts.get("ending") or "").strip(),
        },
        "plotPoints": [
            str(item).strip()
            for item in (parsed.get("plotPoints") or [])
            if str(item).strip()
        ],
        "centralConflict": str(parsed.get("centralConflict") or "").strip(),
        "themes": [
            str(item).strip()
            for item in (parsed.get("themes") or [])
            if str(item).strip()
        ],
        "characters": [
            {
                "name": str(c.get("name") or "Unnamed").strip(),
                "role": str(c.get("role") or "Supporting").strip(),
                "description": str(c.get("description") or "").strip(),
            }
            for c in (parsed.get("characters") or [])
            if isinstance(c, dict)
        ],
    }


VALID_BLOCK_TYPES = {"action", "character", "parenthetical", "dialogue", "transition"}


def generate_screenplay(
    api_key: str,
    model: str,
    *,
    story: dict,
    preferences: dict | None = None,
) -> dict:
    """Generate a structured scene-by-scene screenplay from a story using Groq."""
    client = get_groq_client(api_key)
    prefs = preferences or {}

    system_prompt = (
        "You are an acclaimed feature film screenwriter. "
        "Adapt the provided story treatment into a professional, scene-by-scene screenplay. "
        "Follow the original story's plot, preserve character names and consistency, "
        "write all scene headings, descriptions, action, and character dialogue in the requested language "
        f"({(prefs.get('language') or 'English').strip() or 'English'}), "
        "and do not introduce unrelated characters or plotlines. "
        "Respond ONLY with a valid JSON object using this exact schema:\n"
        "{\n"
        '  "title": "string",\n'
        '  "scenes": [\n'
        "    {\n"
        '      "number": "1",\n'
        '      "heading": "INT. LOCATION - TIME",\n'
        '      "description": "Concise 1-2 sentence scene summary",\n'
        '      "blocks": [\n'
        '        {"type": "action", "text": "Visual action description."},\n'
        '        {"type": "character", "text": "CHARACTER NAME"},\n'
        '        {"type": "parenthetical", "text": "(quietly)"},\n'
        '        {"type": "dialogue", "text": "Spoken dialogue."},\n'
        '        {"type": "transition", "text": "CUT TO:"}\n'
        "      ]\n"
        "    }\n"
        "  ]\n"
        "}\n"
        "Every block type MUST be one of: action, character, parenthetical, dialogue, transition. "
        "Generate exactly 3 concise, well-paced scenes representing the beginning, middle, and ending. "
        "Keep action and dialogue tight so the complete JSON fits cleanly."
    )

    acts = story.get("acts") if isinstance(story.get("acts"), dict) else {}
    plot_points = story.get("plotPoints") or []
    characters = story.get("characters") or []

    char_lines = "\n".join(
        f"- {c.get('name', 'Character')} ({c.get('role', 'Role')}): {c.get('description', '')}"
        for c in characters
        if isinstance(c, dict)
    )
    plot_lines = "\n".join(f"- {pt}" for pt in plot_points)

    user_prompt = (
        f"Story Title: {story.get('title', 'Untitled')}\n"
        f"Premise: {story.get('premise', '')}\n"
        f"Synopsis: {story.get('synopsis', '')}\n"
        f"Central Conflict: {story.get('centralConflict', '')}\n"
        f"Beginning: {acts.get('beginning', '')}\n"
        f"Middle: {acts.get('middle', '')}\n"
        f"Ending: {acts.get('ending', '')}\n"
        f"Main Plot Points:\n{plot_lines}\n"
        f"Characters:\n{char_lines}\n"
        f"Preferences: Format={prefs.get('format', 'Feature Film')}, "
        f"Tone={prefs.get('tone', 'Cinematic')}, "
        f"Style={prefs.get('styleNotes', 'Standard industry screenplay format')}\n\n"
        "Write the 3-scene screenplay (beginning, middle, ending) in strict JSON."
    )

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.75,
        max_tokens=800,
        response_format={"type": "json_object"},
    )

    raw_content = (completion.choices[0].message.content or "").strip()
    if not raw_content:
        raise ValueError("Groq returned an empty screenplay response.")

    try:
        parsed = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        raise ValueError("Groq returned an invalid JSON screenplay format.") from exc

    raw_scenes = parsed.get("scenes")
    if not isinstance(raw_scenes, list) or len(raw_scenes) == 0:
        raise ValueError("Groq did not return any screenplay scenes.")

    normalized_scenes = []
    for idx, scene in enumerate(raw_scenes, start=1):
        if not isinstance(scene, dict):
            continue
        raw_blocks = scene.get("blocks") if isinstance(scene.get("blocks"), list) else []
        blocks = []
        for blk in raw_blocks:
            if not isinstance(blk, dict):
                continue
            b_type = str(blk.get("type") or "action").strip().lower()
            if b_type not in VALID_BLOCK_TYPES:
                b_type = "action"
            b_text = str(blk.get("text") or "").strip()
            if not b_text:
                continue
            if b_type in {"character", "transition"}:
                b_text = b_text.upper()
            blocks.append({"type": b_type, "text": b_text})

        heading = str(scene.get("heading") or f"INT. SCENE {idx} - DAY").strip().upper()
        description = str(scene.get("description") or scene.get("summary") or "").strip()
        normalized_scenes.append(
            {
                "id": f"sc-{idx}",
                "number": str(scene.get("number") or idx),
                "heading": heading,
                "summary": description,
                "description": description,
                "blocks": blocks,
            }
        )

    if not normalized_scenes:
        raise ValueError("Groq returned scenes in an unrecognized format.")

    return {
        "title": str(parsed.get("title") or story.get("title") or "Untitled Screenplay").strip(),
        "scenes": normalized_scenes,
    }


def generate_characters(
    api_key: str,
    model: str,
    *,
    story: dict,
    count: int = 3,
) -> list[dict]:
    """Generate structured character profiles from a saved story using Groq."""
    client = get_groq_client(api_key)

    system_prompt = (
        "You are a film development executive and character architect. "
        "Based on the provided story, generate detailed, consistent character profiles. "
        "Respond ONLY with a valid JSON object using this exact schema:\n"
        "{\n"
        '  "characters": [\n'
        "    {\n"
        '      "name": "string",\n'
        '      "age": "string",\n'
        '      "gender": "string",\n'
        '      "role": "Protagonist | Deuteragonist | Antagonist | Supporting",\n'
        '      "appearance": "concise physical appearance",\n'
        '      "traits": ["trait1", "trait2", "trait3"],\n'
        '      "backstory": "concise background",\n'
        '      "motivation": "core motivation",\n'
        '      "goals": "primary goal",\n'
        '      "strengths": "key strengths",\n'
        '      "weaknesses": "key flaws",\n'
        '      "fears": "deepest fear",\n'
        '      "relationships": "key relationships with other characters",\n'
        '      "arc": "character arc and development"\n'
        "    }\n"
        "  ]\n"
        "}\n"
        "Keep each field concise (1 short sentence) so all profiles fit cleanly."
    )

    existing_chars = story.get("characters") or []
    char_hints = "\n".join(
        f"- {c.get('name', '')} ({c.get('role', '')}): {c.get('description', '')}"
        for c in existing_chars
        if isinstance(c, dict)
    )

    user_prompt = (
        f"Story Title: {story.get('title', 'Untitled')}\n"
        f"Premise: {story.get('premise', '')}\n"
        f"Synopsis: {story.get('synopsis', '')}\n"
        f"Central Conflict: {story.get('centralConflict', '')}\n"
        f"Suggested Characters:\n{char_hints}\n\n"
        f"Generate exactly {count} complete character profiles in strict JSON."
    )

    create_kwargs = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.75,
        "max_tokens": 800,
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

    raw_content = (completion.choices[0].message.content or "").strip()
    if raw_content.startswith("```"):
        raw_content = re.sub(r"^```(?:json)?\s*\n?", "", raw_content, flags=re.IGNORECASE)
        raw_content = re.sub(r"\n?```\s*$", "", raw_content).strip()
    if not raw_content:
        raise ValueError("Groq returned an empty character response.")

    try:
        parsed = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        raise ValueError("Groq returned an invalid JSON character format.") from exc

    raw_chars = parsed.get("characters")
    if not isinstance(raw_chars, list) or len(raw_chars) == 0:
        raise ValueError("Groq did not return any character profiles.")

    valid_roles = {"Protagonist", "Deuteragonist", "Antagonist", "Supporting"}
    normalized = []
    for c in raw_chars:
        if not isinstance(c, dict):
            continue
        name = str(c.get("name") or "").strip()
        if not name:
            continue
        role = str(c.get("role") or "Supporting").strip()
        if role not in valid_roles:
            role = "Supporting"
        traits = [
            str(t).strip()
            for t in (c.get("traits") or [])
            if str(t).strip()
        ]
        normalized.append(
            {
                "name": name,
                "age": str(c.get("age") or "").strip(),
                "gender": str(c.get("gender") or "").strip(),
                "role": role,
                "appearance": str(c.get("appearance") or "").strip(),
                "traits": traits[:5],
                "backstory": str(c.get("backstory") or "").strip(),
                "motivation": str(c.get("motivation") or "").strip(),
                "goals": str(c.get("goals") or "").strip(),
                "strengths": str(c.get("strengths") or "").strip(),
                "weaknesses": str(c.get("weaknesses") or "").strip(),
                "fears": str(c.get("fears") or "").strip(),
                "relationships": str(c.get("relationships") or "").strip(),
                "arc": str(c.get("arc") or "").strip(),
            }
        )

    if not normalized:
        raise ValueError("Groq returned characters in an unrecognized format.")
    return normalized


def check_character_consistency(
    api_key: str,
    model: str,
    *,
    character: dict,
    memories: list[dict],
    new_details: str,
) -> dict:
    """Compare newly written character details against saved profile and memory facts."""
    client = get_groq_client(api_key)

    system_prompt = (
        "You are a film script supervisor and continuity editor. "
        "Compare the newly written character details against the established character profile "
        "and memory facts. Clearly distinguish ACTUAL CONTRADICTIONS (e.g., eye color changing, "
        "unexplained personality reversal, contradicting established events/relationships) from "
        "POSSIBLE CHARACTER DEVELOPMENT (changes plausibly explained by the character's arc). "
        "Respond ONLY with a valid JSON object using this exact schema:\n"
        "{\n"
        '  "status": "consistent | development | contradiction",\n'
        '  "summary": "1-2 sentence overall assessment",\n'
        '  "contradictions": [\n'
        '    {"aspect": "string", "establishedFact": "string", "newDetail": "string", "explanation": "string"}\n'
        "  ],\n"
        '  "possibleDevelopments": [\n'
        '    {"aspect": "string", "observation": "string", "rationale": "string"}\n'
        "  ]\n"
        "}"
    )

    memory_lines = "\n".join(
        f"- [{m.get('category', 'Fact')}] {m.get('fact', '')}"
        for m in memories
    )

    user_prompt = (
        f"Established Character Profile:\n"
        f"Name: {character.get('name', '')} | Age: {character.get('age', '')} | Gender: {character.get('gender', '')} | Role: {character.get('role', '')}\n"
        f"Appearance: {character.get('appearance', '')}\n"
        f"Personality Traits: {', '.join(character.get('traits') or [])}\n"
        f"Backstory: {character.get('backstory', '')}\n"
        f"Motivation: {character.get('motivation', '')} | Goals: {character.get('goals', '')}\n"
        f"Strengths: {character.get('strengths', '')} | Weaknesses: {character.get('weaknesses', '')} | Fears: {character.get('fears', '')}\n"
        f"Relationships: {character.get('relationships', '')}\n"
        f"Character Arc: {character.get('arc', '')}\n\n"
        f"Stored Character Memory Facts:\n{memory_lines or 'None recorded yet.'}\n\n"
        f"Newly Written Character Details / Scene Excerpt:\n{new_details}\n\n"
        "Analyze for contradictions vs character development in strict JSON."
    )

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=600,
        response_format={"type": "json_object"},
    )

    raw_content = (completion.choices[0].message.content or "").strip()
    if not raw_content:
        raise ValueError("Groq returned an empty consistency check response.")

    try:
        parsed = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        raise ValueError("Groq returned an invalid JSON consistency response.") from exc

    status = str(parsed.get("status") or "consistent").strip().lower()
    if status not in {"consistent", "development", "contradiction"}:
        status = "consistent"

    return {
        "status": status,
        "summary": str(parsed.get("summary") or "").strip(),
        "contradictions": [
            {
                "aspect": str(item.get("aspect") or "").strip(),
                "establishedFact": str(item.get("establishedFact") or "").strip(),
                "newDetail": str(item.get("newDetail") or "").strip(),
                "explanation": str(item.get("explanation") or "").strip(),
            }
            for item in (parsed.get("contradictions") or [])
            if isinstance(item, dict)
        ],
        "possibleDevelopments": [
            {
                "aspect": str(item.get("aspect") or "").strip(),
                "observation": str(item.get("observation") or "").strip(),
                "rationale": str(item.get("rationale") or "").strip(),
            }
            for item in (parsed.get("possibleDevelopments") or [])
            if isinstance(item, dict)
        ],
    }


def analyze_scene(
    api_key: str,
    model: str,
    *,
    scene: dict,
    screenplay_title: str = "",
) -> dict:
    """Analyze a single screenplay scene for production breakdown using Groq AI."""
    client = get_groq_client(api_key)

    system_prompt = (
        "You are an experienced film 1st Assistant Director and script supervisor. "
        "Analyze the provided screenplay scene and extract a structured production breakdown. "
        "Respond ONLY with a valid JSON object using this exact schema:\n"
        "{\n"
        '  "sceneNumber": "string",\n'
        '  "sceneHeading": "string",\n'
        '  "interiorExterior": "INT. | EXT. | INT./EXT.",\n'
        '  "location": "string",\n'
        '  "timeOfDay": "string",\n'
        '  "summary": "concise 1-2 sentence scene summary",\n'
        '  "characters": ["string"],\n'
        '  "props": ["string"],\n'
        '  "costumes": ["string"],\n'
        '  "setRequirements": ["string"],\n'
        '  "emotionalTone": "string",\n'
        '  "importantActions": ["string"],\n'
        '  "continuityNotes": ["string"],\n'
        '  "productionRequirements": ["string"]\n'
        "}\n"
        "Keep every array concise (2-5 short items) so the JSON fits cleanly."
    )

    blocks_text = "\n".join(
        f"[{b.get('type', 'action').upper()}] {b.get('text', '')}"
        for b in (scene.get("blocks") or [])
        if isinstance(b, dict) and b.get("text")
    )

    user_prompt = (
        f"Screenplay Title: {screenplay_title or 'Untitled'}\n"
        f"Scene Number: {scene.get('number', '1')}\n"
        f"Scene Heading: {scene.get('heading', '')}\n"
        f"Scene Description: {scene.get('description') or scene.get('summary') or ''}\n"
        f"Scene Content:\n{blocks_text or 'No dialogue/action blocks provided.'}\n\n"
        "Provide the complete scene analysis in strict JSON."
    )

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.35,
        max_tokens=700,
        response_format={"type": "json_object"},
    )

    raw_content = (completion.choices[0].message.content or "").strip()
    if not raw_content:
        raise ValueError("Groq returned an empty scene analysis response.")

    try:
        parsed = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        raise ValueError("Groq returned an invalid JSON scene analysis format.") from exc

    def _str_list(key: str) -> list[str]:
        val = parsed.get(key)
        if not isinstance(val, list):
            return []
        return [str(x).strip() for x in val if str(x).strip()]

    return {
        "sceneNumber": str(parsed.get("sceneNumber") or scene.get("number") or "1").strip(),
        "sceneHeading": str(parsed.get("sceneHeading") or scene.get("heading") or "").strip(),
        "interiorExterior": str(parsed.get("interiorExterior") or "").strip(),
        "location": str(parsed.get("location") or "").strip(),
        "timeOfDay": str(parsed.get("timeOfDay") or "").strip(),
        "summary": str(parsed.get("summary") or scene.get("description") or "").strip(),
        "characters": _str_list("characters"),
        "props": _str_list("props"),
        "costumes": _str_list("costumes"),
        "setRequirements": _str_list("setRequirements"),
        "emotionalTone": str(parsed.get("emotionalTone") or "").strip(),
        "importantActions": _str_list("importantActions"),
        "continuityNotes": _str_list("continuityNotes"),
        "productionRequirements": _str_list("productionRequirements"),
    }


def _build_scene_breakdown(scenes: list[dict], analyses_by_scene: dict) -> list[dict]:
    """Build Section A (Production Breakdown) from saved scenes and scene analyses."""
    breakdown = []
    for idx, sc in enumerate(scenes, start=1):
        sc_id = str(sc.get("id") or f"sc-{idx}")
        heading = str(sc.get("heading") or "").strip()
        saved_a = analyses_by_scene.get(sc_id, {})

        # Derive INT./EXT. and time from heading if not yet analyzed
        int_ext = saved_a.get("interiorExterior") or (
            "INT./EXT."
            if "INT./EXT." in heading
            else "EXT."
            if heading.startswith("EXT")
            else "INT."
        )
        parts = [p.strip() for p in heading.split("-")]
        fallback_loc = parts[0].replace("INT.", "").replace("EXT.", "").strip() if parts else heading
        fallback_time = parts[-1] if len(parts) > 1 else "DAY"

        # Derive character names from blocks if not yet analyzed
        block_chars = []
        for b in sc.get("blocks") or []:
            if isinstance(b, dict) and b.get("type") == "character" and b.get("text"):
                name = str(b["text"]).strip()
                if name and name not in block_chars:
                    block_chars.append(name)

        breakdown.append(
            {
                "sceneId": sc_id,
                "sceneNumber": str(saved_a.get("sceneNumber") or sc.get("number") or idx),
                "sceneHeading": heading,
                "location": saved_a.get("location") or fallback_loc or "TBD",
                "interiorExterior": int_ext,
                "timeOfDay": saved_a.get("timeOfDay") or fallback_time,
                "characters": saved_a.get("characters") or block_chars,
                "props": saved_a.get("props") or [],
                "costumes": saved_a.get("costumes") or [],
                "setRequirements": saved_a.get("setRequirements") or [],
            }
        )
    return breakdown


def generate_production_plan(
    api_key: str,
    model: str,
    *,
    project: dict,
    screenplay: dict,
    analyses: list[dict],
    currency: str = "USD",
    target_budget: str = "",
) -> dict:
    """Generate a film production plan (schedule, resources, budget, risks) via Groq."""
    client = get_groq_client(api_key)

    analyses_by_scene = {
        str(a.get("sceneId")): (a.get("analysis") or {})
        for a in analyses
        if isinstance(a, dict)
    }
    scenes = screenplay.get("scenes") or []
    breakdown = _build_scene_breakdown(scenes, analyses_by_scene)

    system_prompt = (
        "You are an experienced film Line Producer and Unit Production Manager. "
        "Using the provided scene breakdown, create a practical production plan. "
        "Group scenes efficiently by location where practical without breaking story continuity. "
        "Respond ONLY with a valid JSON object using this exact schema:\n"
        "{\n"
        '  "shootingSchedule": [\n'
        "    {\n"
        '      "day": "Day 01",\n'
        '      "scenes": ["SC 1"],\n'
        '      "location": "string",\n'
        '      "characters": ["string"],\n'
        '      "estimatedDuration": "e.g. 6 hours",\n'
        '      "prepRequirements": "concise prep note"\n'
        "    }\n"
        "  ],\n"
        '  "resources": {\n'
        '    "locations": ["string"],\n'
        '    "propsChecklist": ["string"],\n'
        '    "costumesChecklist": ["string"],\n'
        '    "equipment": ["string"],\n'
        '    "crew": ["string"]\n'
        "  },\n"
        '  "budget": {\n'
        '    "totalEstimated": "string",\n'
        '    "categories": {\n'
        '      "locationExpenses": "string",\n'
        '      "castExpenses": "string",\n'
        '      "crewExpenses": "string",\n'
        '      "equipment": "string",\n'
        '      "propsAndCostumes": "string",\n'
        '      "transport": "string",\n'
        '      "foodAndAccommodation": "string",\n'
        '      "postProduction": "string",\n'
        '      "contingency": "string"\n'
        "    }\n"
        "  },\n"
        '  "risks": [\n'
        "    {\n"
        '      "category": "string",\n'
        '      "riskLevel": "High | Medium | Low",\n'
        '      "issue": "string",\n'
        '      "mitigation": "string"\n'
        "    }\n"
        "  ]\n"
        "}\n"
        "Keep arrays concise (2-4 items each) so the complete JSON fits cleanly."
    )

    breakdown_summary = "\n".join(
        f"- SC {b['sceneNumber']}: {b['sceneHeading']} | {b['interiorExterior']} | {b['location']} | {b['timeOfDay']} | Cast: {', '.join(b['characters']) or 'TBD'} | Props: {', '.join(b['props']) or 'None'}"
        for b in breakdown
    )

    user_prompt = (
        f"Project: {project.get('title', 'Untitled')} ({project.get('genre', '')}, {project.get('format', '')})\n"
        f"Screenplay: {screenplay.get('title', 'Untitled')}\n"
        f"Currency: {currency}\n"
        f"Optional Target Budget: {target_budget or 'Not specified (estimate realistic indie budget)'}\n"
        f"Scene Breakdown:\n{breakdown_summary}\n\n"
        "Generate the shooting schedule, production resources, budget estimation, and risk analysis in strict JSON."
    )

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.4,
        max_tokens=800,
        response_format={"type": "json_object"},
    )

    raw_content = (completion.choices[0].message.content or "").strip()
    if not raw_content:
        raise ValueError("Groq returned an empty production plan response.")

    try:
        parsed = json.loads(raw_content)
    except json.JSONDecodeError as exc:
        raise ValueError("Groq returned an invalid JSON production plan format.") from exc

    def _str_list(obj: dict, key: str) -> list[str]:
        val = obj.get(key) if isinstance(obj, dict) else []
        if not isinstance(val, list):
            return []
        return [str(x).strip() for x in val if str(x).strip()]

    schedule = []
    for idx, item in enumerate(parsed.get("shootingSchedule") or [], start=1):
        if not isinstance(item, dict):
            continue
        schedule.append(
            {
                "id": f"day-{idx}",
                "day": str(item.get("day") or f"Day {idx:02d}").strip(),
                "scenes": [str(s).strip() for s in (item.get("scenes") or []) if str(s).strip()],
                "location": str(item.get("location") or "TBD").strip(),
                "characters": [str(c).strip() for c in (item.get("characters") or []) if str(c).strip()],
                "estimatedDuration": str(item.get("estimatedDuration") or "8 hours").strip(),
                "prepRequirements": str(item.get("prepRequirements") or "").strip(),
                "status": "Scheduled",
            }
        )

    raw_res = parsed.get("resources") if isinstance(parsed.get("resources"), dict) else {}
    resources = {
        "locations": _str_list(raw_res, "locations"),
        "propsChecklist": _str_list(raw_res, "propsChecklist"),
        "costumesChecklist": _str_list(raw_res, "costumesChecklist"),
        "equipment": _str_list(raw_res, "equipment"),
        "crew": _str_list(raw_res, "crew"),
    }

    raw_budget = parsed.get("budget") if isinstance(parsed.get("budget"), dict) else {}
    raw_cats = raw_budget.get("categories") if isinstance(raw_budget.get("categories"), dict) else {}
    budget = {
        "currency": currency,
        "targetBudget": target_budget,
        "disclaimer": "AI-generated estimate for planning purposes only — not actual market quotations.",
        "totalEstimated": str(raw_budget.get("totalEstimated") or "TBD").strip(),
        "categories": {
            "locationExpenses": str(raw_cats.get("locationExpenses") or "TBD").strip(),
            "castExpenses": str(raw_cats.get("castExpenses") or "TBD").strip(),
            "crewExpenses": str(raw_cats.get("crewExpenses") or "TBD").strip(),
            "equipment": str(raw_cats.get("equipment") or "TBD").strip(),
            "propsAndCostumes": str(raw_cats.get("propsAndCostumes") or "TBD").strip(),
            "transport": str(raw_cats.get("transport") or "TBD").strip(),
            "foodAndAccommodation": str(raw_cats.get("foodAndAccommodation") or "TBD").strip(),
            "postProduction": str(raw_cats.get("postProduction") or "TBD").strip(),
            "contingency": str(raw_cats.get("contingency") or "TBD").strip(),
        },
    }

    risks = []
    for item in parsed.get("risks") or []:
        if not isinstance(item, dict):
            continue
        level = str(item.get("riskLevel") or "Medium").strip()
        if level not in {"High", "Medium", "Low"}:
            level = "Medium"
        risks.append(
            {
                "category": str(item.get("category") or "Production").strip(),
                "riskLevel": level,
                "issue": str(item.get("issue") or "").strip(),
                "mitigation": str(item.get("mitigation") or "").strip(),
            }
        )

    return {
        "breakdown": breakdown,
        "shootingSchedule": schedule,
        "resources": resources,
        "budget": budget,
        "risks": risks,
    }
