import os
import subprocess
import json
from datetime import datetime
from .base import EngineResult


class WhisperEngine:
    """Automatic subtitle generation using OpenAI Whisper."""

    def is_available(self) -> bool:
        try:
            import whisper
            return True
        except ImportError:
            return False

    async def transcribe(self, audio_path: str, output_dir: str) -> EngineResult:
        """Transcribe audio and generate subtitles."""
        if not os.path.exists(audio_path):
            return EngineResult(success=False, output_path="", error="Audio file not found")

        try:
            return await self._transcribe_whisper(audio_path, output_dir)
        except ImportError:
            return await self._transcribe_whisper_cli(audio_path, output_dir)

    async def _transcribe_whisper(self, audio_path: str, output_dir: str) -> EngineResult:
        import whisper
        import torch

        device = "cuda" if torch.cuda.is_available() else "cpu"
        model = whisper.load_model("small", device=device)

        result = model.transcribe(audio_path, language="ja", verbose=False)

        segments = result.get("segments", [])
        srt_path = os.path.join(output_dir, "subtitles.srt")
        self._write_srt(segments, srt_path)

        return EngineResult(
            success=True,
            output_path=srt_path,
            metadata={
                "segments": len(segments),
                "language": result.get("language", "ja"),
                "text": result.get("text", ""),
            },
        )

    async def _transcribe_whisper_cli(self, audio_path: str, output_dir: str) -> EngineResult:
        try:
            result = subprocess.run(
                ["whisper", audio_path, "--language", "ja", "--model", "small",
                 "--output_dir", output_dir, "--output_format", "srt"],
                capture_output=True, timeout=300,
            )
            srt_path = os.path.join(output_dir, "subtitles.srt")
            if os.path.exists(srt_path):
                return EngineResult(success=True, output_path=srt_path)
            return EngineResult(success=False, output_path="", error="Whisper CLI failed")
        except FileNotFoundError:
            return EngineResult(success=False, output_path="", error="Whisper CLI not found. Install: pip install openai-whisper")
        except Exception as e:
            return EngineResult(success=False, output_path="", error=str(e))

    def _write_srt(self, segments: list, path: str):
        with open(path, "w", encoding="utf-8") as f:
            for i, seg in enumerate(segments, 1):
                start = self._format_time(seg["start"])
                end = self._format_time(seg["end"])
                text = seg["text"].strip()
                f.write(f"{i}\n{start} --> {end}\n{text}\n\n")

    def _format_time(self, seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds % 1) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    async def burn_subtitles(
        self,
        video_path: str,
        srt_path: str,
        output_path: str,
    ) -> EngineResult:
        """Burn subtitles into video using FFmpeg."""
        from ..tools import get_ffmpeg_path, get_font_path

        ffmpeg = get_ffmpeg_path()
        if not ffmpeg:
            return EngineResult(success=False, output_path=output_path, error="FFmpeg not found")

        font = get_font_path()
        font_part = f":force_style='FontName={font.split('/')[-1].replace('.ttf','').replace('.ttc','')},FontSize=28,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2'" if font else ""

        cmd = [
            ffmpeg,
            "-i", video_path,
            "-vf", f"subtitles={srt_path.replace(chr(92), '/').replace(':', '\\:')}{font_part}",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "23",
            "-c:a", "copy",
            "-movflags", "+faststart",
            "-y",
            output_path,
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, timeout=120)
            if result.returncode == 0 and os.path.exists(output_path):
                return EngineResult(success=True, output_path=output_path)
            return EngineResult(success=False, output_path=output_path, error="Subtitle burn failed")
        except Exception as e:
            return EngineResult(success=False, output_path=output_path, error=str(e))
