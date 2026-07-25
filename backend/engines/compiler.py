import os
import subprocess
import tempfile
from datetime import datetime
from .base import EngineResult
from ..tools import get_ffmpeg_path


class VideoCompiler:
    """Compile multiple horizontal videos into a compilation video."""

    async def compile(
        self,
        video_paths: list[str],
        output_path: str,
        add_transitions: bool = True,
        transition_duration: float = 0.5,
    ) -> EngineResult:
        ffmpeg = get_ffmpeg_path()
        if not ffmpeg:
            return EngineResult(success=False, output_path=output_path, error="FFmpeg not found")

        valid_paths = [p for p in video_paths if os.path.exists(p)]
        if len(valid_paths) < 2:
            return EngineResult(success=False, output_path=output_path, error=f"最低2本の動画が必要です（有効: {len(valid_paths)}本）")

        # Create concat file list
        concat_list = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8")
        for p in valid_paths:
            escaped = p.replace("\\", "/").replace("'", "'\\''")
            concat_list.write(f"file '{escaped}'\n")
        concat_list.close()

        # Use concat demuxer
        cmd = [
            ffmpeg,
            "-f", "concat",
            "-safe", "0",
            "-i", concat_list.name,
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-movflags", "+faststart",
            "-y",
            output_path,
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, timeout=300)
            try:
                os.unlink(concat_list.name)
            except Exception:
                pass

            if result.returncode == 0 and os.path.exists(output_path):
                return EngineResult(
                    success=True,
                    output_path=output_path,
                    metadata={"source_count": len(valid_paths), "size_bytes": os.path.getsize(output_path)},
                )
            return EngineResult(success=False, output_path=output_path, error="Compilation failed")
        except subprocess.TimeoutExpired:
            return EngineResult(success=False, output_path=output_path, error="Compilation timeout")
        except Exception as e:
            return EngineResult(success=False, output_path=output_path, error=str(e))


async def check_horizontal_threshold(workspace_id: str, threshold: int = 5) -> dict:
    """Check if horizontal video count exceeds threshold."""
    from .memory import get_horizontal_count
    count = get_horizontal_count(workspace_id)
    triggered = count >= threshold
    return {
        "count": count,
        "threshold": threshold,
        "triggered": triggered,
        "message": f"横動画が{count}本蓄積されました。まとめ動画を作成しますか？" if triggered else "",
    }
