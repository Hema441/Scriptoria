import base64
from io import BytesIO
from pathlib import Path
import secrets
import cv2
from PIL import Image


class VideoValidationError(ValueError):
    """Base exception for video validation and frame extraction errors."""


class UnsupportedVideoFormatError(VideoValidationError):
    """Raised when a video file extension is not supported."""


class VideoTooLargeError(VideoValidationError):
    """Raised when a video file exceeds the maximum allowed byte size."""


class InvalidVideoError(VideoValidationError):
    """Raised when a video file is missing, empty, corrupted, or outside upload dir."""


class VideoDurationExceededError(VideoValidationError):
    """Raised when a video exceeds the maximum allowed duration."""


class VideoMetadataError(VideoValidationError):
    """Raised when valid video metadata cannot be extracted."""


class FrameExtractionError(VideoValidationError):
    """Raised when representative frames cannot be decoded from the video."""


DEFAULT_ALLOWED_EXTENSIONS = {".mp4", ".mov", ".webm"}
DEFAULT_MAX_BYTES = 100 * 1024 * 1024  # 100 MB
DEFAULT_MAX_DURATION_SECONDS = 600  # 10 minutes
DEFAULT_MAX_FRAMES = 3
DEFAULT_MAX_DIMENSION = 1024
DEFAULT_JPEG_QUALITY = 80


def validate_video_path_in_upload_dir(video_path: str | Path, upload_dir: str | Path) -> Path:
    """Ensure video_path resolves strictly inside the configured VFX upload directory."""
    if not video_path or not upload_dir:
        raise InvalidVideoError("Video path and upload directory are required.")

    resolved_upload = Path(upload_dir).resolve()
    resolved_video = Path(video_path).resolve()

    if resolved_video == resolved_upload or not resolved_video.is_relative_to(resolved_upload):
        raise InvalidVideoError("Access to video paths outside the upload directory is forbidden.")

    if not resolved_video.exists() or not resolved_video.is_file():
        raise InvalidVideoError("Video file does not exist.")

    return resolved_video


def generate_secure_video_path(
    upload_dir: str | Path,
    project_id: int,
    original_filename: str,
    allowed_extensions: set[str] | None = None,
) -> tuple[str, Path]:
    """Generate a secure random filename inside upload_dir/<project_id>/."""
    exts = allowed_extensions or DEFAULT_ALLOWED_EXTENSIONS
    ext = Path(original_filename or "").suffix.lower()
    if ext not in exts:
        raise UnsupportedVideoFormatError(
            f"Unsupported video format '{ext or 'unknown'}'. Allowed: {', '.join(sorted(exts))}."
        )

    target_dir = (Path(upload_dir).resolve() / str(int(project_id))).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{secrets.token_hex(16)}{ext}"
    return stored_filename, target_dir / stored_filename


def _read_validated_metadata(
    cap: cv2.VideoCapture,
    file_size_bytes: int,
    max_duration_seconds: int,
) -> dict:
    """Read and validate OpenCV capture metadata."""
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    if fps <= 0 or fps > 240:
        raise VideoMetadataError("Could not determine a valid video frame rate (FPS).")
    if frame_count <= 0:
        raise VideoMetadataError("Could not determine a valid video frame count.")
    if width <= 0 or height <= 0:
        raise VideoMetadataError("Could not determine valid video resolution.")

    duration_seconds = round(frame_count / fps, 2)
    if duration_seconds <= 0:
        raise VideoMetadataError("Video duration must be greater than zero.")
    if duration_seconds > max_duration_seconds:
        raise VideoDurationExceededError(
            f"Video duration ({duration_seconds}s) exceeds maximum allowed ({max_duration_seconds}s)."
        )

    return {
        "duration_seconds": duration_seconds,
        "fps": round(fps, 2),
        "width": width,
        "height": height,
        "frame_count": frame_count,
        "file_size_bytes": file_size_bytes,
    }


def extract_video_metadata(
    video_path: str | Path,
    *,
    upload_dir: str | Path,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_duration_seconds: int = DEFAULT_MAX_DURATION_SECONDS,
    allowed_extensions: set[str] | None = None,
) -> dict:
    """Validate a server-side video file and return safe metadata."""
    resolved = validate_video_path_in_upload_dir(video_path, upload_dir)
    exts = allowed_extensions or DEFAULT_ALLOWED_EXTENSIONS

    ext = resolved.suffix.lower()
    if ext not in exts:
        raise UnsupportedVideoFormatError(
            f"Unsupported video format '{ext}'. Allowed: {', '.join(sorted(exts))}."
        )

    file_size_bytes = resolved.stat().st_size
    if file_size_bytes <= 0:
        raise InvalidVideoError("Uploaded video file is empty.")
    if file_size_bytes > max_bytes:
        raise VideoTooLargeError(
            f"Video file exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."
        )

    cap = None
    try:
        cap = cv2.VideoCapture(str(resolved))
        if not cap or not cap.isOpened():
            raise InvalidVideoError("Video file could not be opened or decoded.")

        metadata = _read_validated_metadata(cap, file_size_bytes, max_duration_seconds)

        ok, frame = cap.read()
        if not ok or frame is None or frame.size == 0:
            raise InvalidVideoError("Video stream contains no decodable frames.")

        return metadata
    except VideoValidationError:
        raise
    except Exception as exc:
        raise InvalidVideoError("Failed to inspect video file.") from exc
    finally:
        if cap is not None:
            cap.release()


def _encode_frame_to_jpeg_data_url(
    frame_bgr,
    *,
    max_dimension: int = DEFAULT_MAX_DIMENSION,
    jpeg_quality: int = DEFAULT_JPEG_QUALITY,
) -> tuple[str, int, int]:
    """Resize BGR OpenCV frame preserving aspect ratio and encode as JPEG base64 data URL."""
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    img = Image.fromarray(frame_rgb)
    try:
        w, h = img.size
        if max(w, h) > max_dimension:
            img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
        out_w, out_h = img.size
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=jpeg_quality, optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}", out_w, out_h
    finally:
        img.close()


def extract_representative_frames(
    video_path: str | Path,
    *,
    upload_dir: str | Path,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_duration_seconds: int = DEFAULT_MAX_DURATION_SECONDS,
    allowed_extensions: set[str] | None = None,
    max_frames: int = DEFAULT_MAX_FRAMES,
    max_dimension: int = DEFAULT_MAX_DIMENSION,
    jpeg_quality: int = DEFAULT_JPEG_QUALITY,
) -> dict:
    """Extract up to 3 representative JPEG base64 frames (15%, 50%, 85% of duration)."""
    metadata = extract_video_metadata(
        video_path,
        upload_dir=upload_dir,
        max_bytes=max_bytes,
        max_duration_seconds=max_duration_seconds,
        allowed_extensions=allowed_extensions,
    )
    resolved = validate_video_path_in_upload_dir(video_path, upload_dir)

    frame_count = metadata["frame_count"]
    fps = metadata["fps"]
    fractions = [0.15, 0.50, 0.85][:max(1, min(max_frames, 3))]

    cap = None
    frames = []
    seen_indices = set()
    try:
        cap = cv2.VideoCapture(str(resolved))
        if not cap or not cap.isOpened():
            raise FrameExtractionError("Video file could not be reopened for frame extraction.")

        for frac in fractions:
            target_idx = min(frame_count - 1, max(0, int(frame_count * frac)))
            if target_idx in seen_indices and frame_count > len(seen_indices):
                target_idx = min(frame_count - 1, target_idx + 1)
            seen_indices.add(target_idx)

            cap.set(cv2.CAP_PROP_POS_FRAMES, target_idx)
            ok, frame = cap.read()
            if (not ok or frame is None or frame.size == 0) and target_idx > 0:
                cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, target_idx - 1))
                ok, frame = cap.read()

            if not ok or frame is None or frame.size == 0:
                continue

            data_url, out_w, out_h = _encode_frame_to_jpeg_data_url(
                frame,
                max_dimension=max_dimension,
                jpeg_quality=jpeg_quality,
            )
            frames.append(
                {
                    "index": len(frames) + 1,
                    "timestampSeconds": round(target_idx / fps, 2),
                    "width": out_w,
                    "height": out_h,
                    "dataUrl": data_url,
                }
            )

        if not frames:
            raise FrameExtractionError("No representative frames could be decoded from the video.")

        return {
            "metadata": metadata,
            "frames": frames,
        }
    except VideoValidationError:
        raise
    except Exception as exc:
        raise FrameExtractionError("Unexpected error during frame extraction.") from exc
    finally:
        if cap is not None:
            cap.release()
