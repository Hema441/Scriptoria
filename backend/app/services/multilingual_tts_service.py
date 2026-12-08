"""Unified multilingual MP3 TTS router: Sarvam AI (8 Indian/English) + Edge Neural TTS (Spanish, French, Arabic, Japanese)."""

import asyncio
import logging
import threading

import edge_tts

logger = logging.getLogger(__name__)

from app.services.sarvam_service import (
    ALL_12_LANGUAGES,
    DEFAULT_BULBUL_V4_SPEAKER,
    MAX_TTS_CHARS,
    SARVAM_SUPPORTED_LANGUAGES,
    SUPPORTED_BULBUL_V4_SPEAKERS,
    SarvamUpstreamError,
    SarvamValidationError,
    synthesize_speech_multilingual as synthesize_sarvam_speech,
)

EDGE_TTS_VOICES = {
    "Spanish": {
        "female": "es-ES-ElviraNeural",
        "male": "es-ES-AlvaroNeural",
        "neutral": "es-ES-ElviraNeural",
        "bcp47": "es-ES",
    },
    "French": {
        "female": "fr-FR-DeniseNeural",
        "male": "fr-FR-HenriNeural",
        "neutral": "fr-FR-DeniseNeural",
        "bcp47": "fr-FR",
    },
    "Arabic": {
        "female": "ar-SA-ZariyahNeural",
        "male": "ar-SA-HamedNeural",
        "neutral": "ar-SA-ZariyahNeural",
        "bcp47": "ar-SA",
    },
    "Japanese": {
        "female": "ja-JP-NanamiNeural",
        "male": "ja-JP-KeitaNeural",
        "neutral": "ja-JP-NanamiNeural",
        "bcp47": "ja-JP",
    },
}


def _pace_to_edge_rate(pace: float) -> str:
    pct = int(round((float(pace) - 1.0) * 100))
    pct = max(-50, min(100, pct))
    return f"{pct:+d}%"


def _run_async(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    result_box = {}
    exc_box = {}

    def _runner():
        try:
            result_box["value"] = asyncio.run(coro)
        except Exception as exc:  # pragma: no cover
            exc_box["error"] = exc

    t = threading.Thread(target=_runner, daemon=True)
    t.start()
    t.join(timeout=45)
    if "error" in exc_box:
        raise exc_box["error"]
    if "value" not in result_box:
        raise TimeoutError("Edge Neural TTS synthesis timed out.")
    return result_box["value"]


async def _edge_tts_mp3_bytes(text: str, voice: str, rate_str: str) -> bytes:
    communicate = edge_tts.Communicate(text, voice, rate=rate_str)
    chunks = []
    async for item in communicate.stream():
        if item.get("type") == "audio" and item.get("data"):
            chunks.append(item["data"])
    return b"".join(chunks)


def synthesize_edge_neural_speech(
    text: str,
    *,
    language: str,
    voice_gender: str = "female",
    pace: float = 1.0,
    max_chars: int = MAX_TTS_CHARS,
) -> dict:
    """Synthesize Spanish, French, Arabic, or Japanese text into base64 MP3 via Edge Neural TTS."""
    import base64

    clean_lang = (language or "").strip()
    voice_cfg = EDGE_TTS_VOICES.get(clean_lang)
    if not voice_cfg:
        raise SarvamValidationError(f"Unsupported language for Edge Neural TTS: {clean_lang}")

    clean_text = (text or "").strip()
    if not clean_text:
        raise SarvamValidationError("Text is required for speech synthesis.")
    if len(clean_text) > max_chars:
        raise SarvamValidationError(f"Text exceeds the {max_chars}-character TTS limit.")

    try:
        numeric_pace = float(pace)
    except (TypeError, ValueError) as exc:
        raise SarvamValidationError("Invalid speech speed value.") from exc
    if numeric_pace < 0.5 or numeric_pace > 2.0:
        raise SarvamValidationError("Speech speed must be between 0.5 and 2.0.")

    gender_key = (voice_gender or "female").strip().lower()
    if gender_key not in {"female", "male", "neutral"}:
        gender_key = "female"
    selected_voice = voice_cfg[gender_key]
    rate_str = _pace_to_edge_rate(numeric_pace)

    try:
        mp3_bytes = _run_async(_edge_tts_mp3_bytes(clean_text, selected_voice, rate_str))
    except Exception as exc:
        raise SarvamUpstreamError(
            f"Edge Neural TTS failed for {clean_lang}: {exc.__class__.__name__}.",
            status_code=502,
        ) from exc

    if not mp3_bytes:
        raise SarvamUpstreamError(
            f"Edge Neural TTS returned empty audio for {clean_lang}.",
            status_code=502,
        )

    return {
        "audioBase64": base64.b64encode(mp3_bytes).decode("ascii"),
        "audioFormat": "mp3",
        "language": clean_lang,
        "languageCode": voice_cfg["bcp47"],
        "speaker": selected_voice,
        "voiceGender": gender_key,
        "provider": "edge_tts",
        "model": "microsoft-edge-neural",
    }


def synthesize_any_supported_language(
    *,
    sarvam_api_key: str,
    text: str,
    language: str = "English",
    speaker: str = DEFAULT_BULBUL_V4_SPEAKER,
    voice_gender: str = "female",
    pace: float = 1.0,
    sarvam_model: str = "bulbul:v4-flash",
    max_chars: int = MAX_TTS_CHARS,
) -> dict:
    """Route TTS automatically to Sarvam AI (8 languages) or Edge Neural TTS (4 languages)."""
    clean_lang = (language or "English").strip() or "English"
    if clean_lang not in ALL_12_LANGUAGES:
        raise SarvamValidationError(
            f"Unsupported language '{clean_lang}'. Supported languages: {', '.join(ALL_12_LANGUAGES)}."
        )

    if clean_lang in SARVAM_SUPPORTED_LANGUAGES:
        chosen_speaker = (speaker or DEFAULT_BULBUL_V4_SPEAKER).strip()
        if chosen_speaker not in SUPPORTED_BULBUL_V4_SPEAKERS:
            chosen_speaker = (
                "tarun_te_narration"
                if (voice_gender or "").strip().lower() == "male"
                else DEFAULT_BULBUL_V4_SPEAKER
            )
        logger.info(
            "TTS_DISPATCH language=%s provider=sarvam_ai lang_code=%s speaker=%s text_len=%d",
            clean_lang,
            SARVAM_SUPPORTED_LANGUAGES[clean_lang],
            chosen_speaker,
            len(text or ""),
        )
        res = synthesize_sarvam_speech(
            sarvam_api_key,
            text,
            language=clean_lang,
            model=sarvam_model,
            speaker=chosen_speaker,
            pace=pace,
            max_chars=max_chars,
        )
        res["provider"] = "sarvam_ai"
        return res

    logger.info(
        "TTS_DISPATCH language=%s provider=edge_tts lang_code=%s gender=%s text_len=%d",
        clean_lang,
        EDGE_TTS_VOICES[clean_lang]["bcp47"],
        voice_gender,
        len(text or ""),
    )
    return synthesize_edge_neural_speech(
        text,
        language=clean_lang,
        voice_gender=voice_gender,
        pace=pace,
        max_chars=max_chars,
    )


def get_multilingual_tts_capabilities() -> dict:
    """Describe provider routing and MP3 support across all 12 languages."""
    items = []
    for lang in ALL_12_LANGUAGES:
        if lang in SARVAM_SUPPORTED_LANGUAGES:
            items.append({
                "language": lang,
                "mp3Supported": True,
                "provider": "sarvam_ai",
                "languageCode": SARVAM_SUPPORTED_LANGUAGES[lang],
            })
        else:
            items.append({
                "language": lang,
                "mp3Supported": True,
                "provider": "edge_tts",
                "languageCode": EDGE_TTS_VOICES[lang]["bcp47"],
            })
    return {
        "languages": items,
        "allSupported": True,
        "sarvamLanguages": list(SARVAM_SUPPORTED_LANGUAGES.keys()),
        "edgeNeuralLanguages": list(EDGE_TTS_VOICES.keys()),
    }
