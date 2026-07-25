import os
import subprocess
from datetime import datetime
from .base import EngineResult
from ..tools import get_ffmpeg_path, get_font_path


class MultiFormatExporter:
    """Export video in multiple aspect ratios: 9:16, 16:9, 1:1."""

    FORMATS = {
        "9:16": {"name": "TikTok/Shorts", "width": 1080, "height": 1920, "icon": "📱"},
        "16:9": {"name": "YouTube横型", "width": 1920, "height": 1080, "icon": "🖥"},
        "1:1": {"name": "Instagram", "width": 1080, "height": 1080, "icon": "📷"},
    }

    def is_available(self) -> bool:
        return get_ffmpeg_path() is not None

    async def export_all(
        self,
        input_path: str,
        output_dir: str,
        formats: list[str] | None = None,
        add_text: str | None = None,
    ) -> dict[str, EngineResult]:
        if formats is None:
            formats = list(self.FORMATS.keys())

        results = {}
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")

        for fmt in formats:
            if fmt not in self.FORMATS:
                continue
            spec = self.FORMATS[fmt]
            output_path = os.path.join(output_dir, f"{spec['name']}_{ts}.mp4")
            results[fmt] = await self._render_format(input_path, output_path, spec, add_text)

        return results

    async def _render_format(
        self, input_path: str, output_path: str, spec: dict, add_text: str | None
    ) -> EngineResult:
        ffmpeg = get_ffmpeg_path()
        if not ffmpeg:
            return EngineResult(success=False, output_path=output_path, error="FFmpeg not found")

        w, h = spec["width"], spec["height"]

        # Scale and crop to fit target aspect ratio
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"

        # Add text overlay
        if add_text:
            font = get_font_path()
            font_part = f"fontfile='{font}':" if font else ""
            clean = add_text.replace("'", "'\\\\''").replace("\n", " ")[:80]
            vf += f",drawtext={font_part}fontsize=28:fontcolor=white:bordercolor=black@0.5:borderw=2:x=(w-text_w)/2:y=h-th-60:text='{clean}'"

        cmd = [
            ffmpeg,
            "-i", input_path,
            "-vf", vf,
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
            result = subprocess.run(cmd, capture_output=True, timeout=120)
            if result.returncode == 0 and os.path.exists(output_path):
                return EngineResult(
                    success=True,
                    output_path=output_path,
                    metadata={"format": f"{w}x{h}", "size_bytes": os.path.getsize(output_path)},
                )
            return EngineResult(success=False, output_path=output_path, error="Render failed")
        except Exception as e:
            return EngineResult(success=False, output_path=output_path, error=str(e))
