import subprocess
import os
from .base import EngineResult


def check_amf_support() -> bool:
    """Check if FFmpeg supports AMF encoder."""
    from ..tools import get_ffmpeg_path
    ffmpeg = get_ffmpeg_path()
    if not ffmpeg:
        return False
    try:
        result = subprocess.run([ffmpeg, "-encoders"], capture_output=True, timeout=10)
        stdout = result.stdout.decode("utf-8", errors="replace") if result.stdout else ""
        return "h264_amf" in stdout
    except Exception:
        return False


def get_best_encoder() -> str:
    """Get the best available video encoder."""
    if check_amf_support():
        return "h264_amf"
    return "libx264"


def get_encoder_params(encoder: str) -> list[str]:
    """Get FFmpeg encoder parameters for the given encoder."""
    if encoder == "h264_amf":
        return [
            "-c:v", "h264_amf",
            "-quality", "balanced",
            "-usage", "transcoding",
        ]
    return [
        "-c:v", "libx264",
        "-preset", "ultrafast",
    ]
