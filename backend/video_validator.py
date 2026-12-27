"""Video integrity validation and safe non-destructive remux repair via ffprobe/ffmpeg."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from utils.safe_paths import resolve_safe_output_path
from utils.subprocess_utils import run_hidden


@dataclass(frozen=True)
class VideoValidationResult:
    status: str  # "Fully playable", "Partially recoverable", "Corrupted", "Integrity unknown"
    format_name: str
    duration_seconds: float | None
    streams_summary: str
    detail: str


def check_ffmpeg_availability() -> tuple[bool, bool]:
    """Return (ffprobe_available, ffmpeg_available)."""
    return shutil.which("ffprobe") is not None, shutil.which("ffmpeg") is not None


def validate_video_file(video_path: str | Path) -> VideoValidationResult:
    """Inspect a recovered video using `ffprobe` when available on PATH."""
    p = Path(video_path)
    if not p.exists() or p.stat().st_size == 0:
        return VideoValidationResult("Corrupted", "Unknown", None, "None", "File is missing or empty.")

    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return VideoValidationResult(
            "Integrity unknown",
            p.suffix.lstrip(".").upper() or "Unknown",
            None,
            "Unavailable",
            "ffprobe is not installed on PATH. Install FFmpeg to validate video streams and duration.",
        )

    cmd = [
        ffprobe, "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(p),
    ]
    try:
        proc = run_hidden(cmd, capture_output=True, text=True, check=False, timeout=60)
    except subprocess.TimeoutExpired:
        return VideoValidationResult("Corrupted", "Unknown", None, "None", "ffprobe validation timed out after 60s.")
    if proc.returncode != 0 or not proc.stdout.strip():
        err = proc.stderr.strip() or "Container header could not be parsed."
        return VideoValidationResult("Corrupted", "Unknown", None, "None", err)

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return VideoValidationResult("Corrupted", "Unknown", None, "None", "Invalid ffprobe JSON output.")

    fmt = data.get("format") or {}
    fmt_name = str(fmt.get("format_name", "Unknown"))
    dur_raw = fmt.get("duration")
    duration = float(dur_raw) if dur_raw is not None else None
    streams = data.get("streams") or []
    stream_desc = ", ".join(
        f"{s.get('codec_type', '?')}:{s.get('codec_name', '?')}" for s in streams
    ) or "No streams"
    stderr_note = proc.stderr.strip()

    if stderr_note:
        return VideoValidationResult(
            "Partially recoverable",
            fmt_name,
            duration,
            stream_desc,
            f"Container warnings/errors detected: {stderr_note}",
        )
    return VideoValidationResult(
        "Fully playable",
        fmt_name,
        duration,
        stream_desc,
        "Container metadata and stream headers parsed cleanly.",
    )


def repair_video_remux(
    input_video_path: str | Path,
    output_dir: str | Path,
) -> Path:
    """Safely remux valid audio/video streams into a SEPARATE copy using `ffmpeg -c copy`."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is not installed on PATH. Install FFmpeg to use video repair.")

    src = Path(input_video_path)
    if not src.exists():
        raise FileNotFoundError(f"Video file not found: '{src}'")

    out_path = resolve_safe_output_path(output_dir, f"{src.stem}_repaired{src.suffix}", rename_on_conflict=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [ffmpeg, "-y", "-err_detect", "ignore_err", "-i", str(src), "-c", "copy", str(out_path)]
    try:
        proc = run_hidden(cmd, capture_output=True, text=True, check=False, timeout=600)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("FFmpeg remux timed out after 600s.") from exc
    if proc.returncode != 0 or not out_path.exists():
        raise RuntimeError(f"FFmpeg remux failed: {proc.stderr.strip() or 'Unknown error'}")
    return out_path
