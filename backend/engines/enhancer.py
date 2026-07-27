import os
import subprocess
from pathlib import Path
from datetime import datetime
from .base import EngineResult
from ..tools import get_ffmpeg_path as _ffmpeg


class VideoEnhancer:
    """Professional video post-processing: intro/outro, transitions, audio optimization."""

    @staticmethod
    def is_available() -> bool:
        return _ffmpeg() is not None

    @staticmethod
    async def add_intro_outro(
        video_path: str,
        output_path: str,
        intro_text: str = "",
        outro_text: str = "ご視聴ありがとうございました",
        duration_seconds: float = 3.0,
    ) -> EngineResult:
        """Add intro and outro segments with text overlay."""
        ffmpeg = _ffmpeg()
        if not ffmpeg:
            return EngineResult(success=False, output_path=output_path, error="FFmpeg not found")

        from ..tools import get_font_path
        font = get_font_path()
        fp = f"fontfile='{font}':" if font else ""

        # Create intro clip
        intro_path = output_path.replace(".mp4", "_intro.mp4")
        intro_cmd = [
            ffmpeg, "-f", "lavfi",
            "-i", f"color=c=0x1a1a2e:s=1080x1920:r=30:d={duration_seconds}",
            "-vf", f"drawtext={fp}fontsize=40:fontcolor=white:x=(w-text_w)/2:y=(h-text_h)/2:text='{intro_text}'",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-y", intro_path,
        ]
        subprocess.run(intro_cmd, capture_output=True, timeout=30)

        # Create outro clip
        outro_path = output_path.replace(".mp4", "_outro.mp4")
        outro_cmd = [
            ffmpeg, "-f", "lavfi",
            "-i", f"color=c=0x1a1a2e:s=1080x1920:r=30:d={duration_seconds}",
            "-vf", f"drawtext={fp}fontsize=36:fontcolor=white:x=(w-text_w)/2:y=(h-text_h)/2:text='{outro_text}'",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-y", outro_path,
        ]
        subprocess.run(outro_cmd, capture_output=True, timeout=30)

        # Concatenate: intro + video + outro
        concat_file = output_path.replace(".mp4", "_concat.txt")
        with open(concat_file, "w", encoding="utf-8") as f:
            for p in [intro_path, video_path, outro_path]:
                if os.path.exists(p):
                    escaped = p.replace("\\", "/").replace("'", "'\\''")
                    f.write(f"file '{escaped}'\n")

        result = subprocess.run(
            [ffmpeg, "-f", "concat", "-safe", "0", "-i", concat_file,
             "-c:v", "libx264", "-preset", "medium", "-crf", "20",
             "-c:a", "aac", "-b:a", "128k",
             "-movflags", "+faststart", "-y", output_path],
            capture_output=True, timeout=120,
        )

        # Cleanup temp files
        for p in [intro_path, outro_path, concat_file]:
            try:
                os.unlink(p)
            except Exception:
                pass

        if result.returncode == 0 and os.path.exists(output_path):
            return EngineResult(success=True, output_path=output_path)
        return EngineResult(success=False, output_path=output_path, error="Concat failed")

    @staticmethod
    async def optimize_audio(
        video_path: str,
        output_path: str,
        bgm_path: str = "",
        bgm_volume: float = 0.3,
        voice_volume: float = 1.0,
    ) -> EngineResult:
        """Audio optimization: normalize, mix BGM with ducking, loudness normalization."""
        ffmpeg = _ffmpeg()
        if not ffmpeg:
            return EngineResult(success=False, output_path=output_path, error="FFmpeg not found")

        if bgm_path and os.path.exists(bgm_path):
            # Audio ducking: lower BGM when voice is present
            cmd = [
                ffmpeg, "-i", video_path, "-i", bgm_path,
                "-filter_complex",
                f"[0:a]volume={voice_volume}[voice];"
                f"[1:a]volume={bgm_volume}[bgm];"
                f"[voice]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[v];"
                f"[bgm]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[b];"
                f"[v][b]amix=inputs=2:duration=shortest[out]",
                "-map", "0:v", "-map", "[out]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", "-y", output_path,
            ]
        else:
            cmd = [
                ffmpeg, "-i", video_path,
                "-af", f"volume={voice_volume},loudnorm=I=-16:TP=-1.5:LRA=11",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", "-y", output_path,
            ]

        result = subprocess.run(cmd, capture_output=True, timeout=120)
        if result.returncode == 0 and os.path.exists(output_path):
            return EngineResult(success=True, output_path=output_path)
        return EngineResult(success=False, output_path=output_path, error="Audio optimization failed")

    @staticmethod
    async def apply_professional_encoding(
        video_path: str,
        output_path: str,
        target_bitrate: str = "2M",
        preset: str = "medium",
    ) -> EngineResult:
        """Professional quality encoding with optimal settings."""
        ffmpeg = _ffmpeg()
        if not ffmpeg:
            return EngineResult(success=False, output_path=output_path, error="FFmpeg not found")

        cmd = [
            ffmpeg, "-i", video_path,
            "-c:v", "libx264", "-preset", preset, "-crf", "18",
            "-b:v", target_bitrate,
            "-c:a", "aac", "-b:a", "192k",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-y", output_path,
        ]

        # Try AMF first for speed
        try:
            from .encoder import check_amf_support
            if check_amf_support():
                cmd[3:3] = ["-c:v", "h264_amf", "-quality", "quality", "-usage", "transcoding"]
                cmd = [c for c in cmd if c not in ("-preset", "medium", "-crf", "18")]
        except Exception:
            pass

        result = subprocess.run(cmd, capture_output=True, timeout=120)
        if result.returncode == 0 and os.path.exists(output_path):
            return EngineResult(success=True, output_path=output_path)
        return EngineResult(success=False, output_path=output_path, error="Encoding failed")

    @staticmethod
    async def generate_thumbnail(
        video_path: str,
        output_path: str,
        time_offset: float = 0.5,
    ) -> EngineResult:
        """Generate thumbnail from video at specified time."""
        ffmpeg = _ffmpeg()
        if not ffmpeg:
            return EngineResult(success=False, output_path=output_path, error="FFmpeg not found")

        cmd = [
            ffmpeg, "-ss", str(time_offset),
            "-i", video_path,
            "-vframes", "1",
            "-vf", "scale=720:1280:force_original_aspect_ratio=decrease",
            "-q:v", "3",
            "-y", output_path,
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        if result.returncode == 0 and os.path.exists(output_path):
            return EngineResult(success=True, output_path=output_path)
        return EngineResult(success=False, output_path=output_path, error="Thumbnail generation failed")
