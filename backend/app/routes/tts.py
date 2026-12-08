from flask import Blueprint, current_app, jsonify, request
from app.services.multilingual_tts_service import (
    get_multilingual_tts_capabilities,
    synthesize_any_supported_language,
)
from app.services.sarvam_service import (
    SarvamConfigurationError,
    SarvamUpstreamError,
    SarvamValidationError,
    narrate_english_chunk_in_telugu,
)
from app.utils.auth import csrf_required, login_required

tts_bp = Blueprint("tts", __name__)


@tts_bp.post("/api/tts/telugu")
@login_required
@csrf_required
def telugu_tts_route():
    """Translate an English story chunk into Telugu and synthesize MP3 audio via Sarvam AI."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    text = payload.get("text")
    speaker = payload.get("speaker") or "kavitha_te_narration"
    pace = payload.get("pace", 1.0)

    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "A non-empty English text chunk is required."}), 400

    api_key = current_app.config.get("SARVAM_API_KEY", "")
    translate_model = current_app.config.get("SARVAM_TRANSLATE_MODEL", "mayura:v1")
    tts_model = current_app.config.get("SARVAM_TTS_MODEL", "bulbul:v4-flash")
    translate_max_chars = int(current_app.config.get("SARVAM_TRANSLATE_MAX_CHARS", 1000))
    tts_max_chars = int(current_app.config.get("SARVAM_TTS_MAX_CHARS", 2500))

    try:
        result = narrate_english_chunk_in_telugu(
            api_key,
            text,
            speaker=speaker,
            pace=pace,
            translate_model=translate_model,
            tts_model=tts_model,
            translate_max_chars=translate_max_chars,
            tts_max_chars=tts_max_chars,
        )
    except SarvamConfigurationError as exc:
        return jsonify({"error": str(exc)}), 503
    except SarvamValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    except SarvamUpstreamError as exc:
        return jsonify({"error": str(exc)}), exc.status_code

    return jsonify(result), 200


@tts_bp.get("/api/tts/capabilities")
@login_required
def tts_capabilities_route():
    """Report MP3 TTS provider routing across all 12 Scriptoria languages."""
    return jsonify(get_multilingual_tts_capabilities()), 200


@tts_bp.post("/api/tts/speak")
@login_required
@csrf_required
def multilingual_tts_route():
    """Synthesize story/dialogue text into MP3 audio across all 12 supported languages."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    text = payload.get("text")
    language = (payload.get("language") or "English").strip() or "English"
    speaker = payload.get("speaker") or "kavitha_te_narration"
    voice_gender = (payload.get("voiceGender") or "female").strip().lower()
    pace = payload.get("pace", 1.0)

    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "A non-empty text chunk is required."}), 400

    api_key = current_app.config.get("SARVAM_API_KEY", "")
    tts_model = current_app.config.get("SARVAM_TTS_MODEL", "bulbul:v4-flash")
    tts_max_chars = int(current_app.config.get("SARVAM_TTS_MAX_CHARS", 2500))

    try:
        result = synthesize_any_supported_language(
            sarvam_api_key=api_key,
            text=text,
            language=language,
            speaker=speaker,
            voice_gender=voice_gender,
            pace=pace,
            sarvam_model=tts_model,
            max_chars=tts_max_chars,
        )
    except SarvamConfigurationError as exc:
        return jsonify({"error": str(exc)}), 503
    except SarvamValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    except SarvamUpstreamError as exc:
        return jsonify({"error": str(exc)}), exc.status_code

    return jsonify(result), 200
