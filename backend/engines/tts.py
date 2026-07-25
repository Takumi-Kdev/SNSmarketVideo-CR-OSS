import os
import subprocess
from pathlib import Path
from .base import TTSEngine, EngineResult
from ..tools import PIPER_DIR, PIPER_EXE, PIPER_MODEL_DIR, find_executable, get_font_path


class SAPIEngine(TTSEngine):
    """Windows SAPI-based TTS engine. Always available on Windows."""

    @property
    def name(self) -> str:
        return "Windows SAPI"

    @property
    def quality(self) -> str:
        return "standard"

    def is_available(self) -> bool:
        return True

    async def generate(self, text: str, output_path: str) -> EngineResult:
        ps1_path = output_path.replace(".wav", ".ps1")
        txt_path = output_path.replace(".wav", ".txt")
        min_expected_size = 1000

        clean_text = text.replace("\n", " ").replace("\r", " ").strip()
        if len(clean_text) > 500:
            clean_text = clean_text[:497] + "..."

        try:
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(clean_text)
        except Exception as e:
            return EngineResult(success=False, output_path=output_path, error=str(e))

        script = f'''
$OutputEncoding = [Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voices = $speech.GetInstalledVoices() | Select-Object -ExpandProperty VoiceInfo | Where-Object {{ $_.Culture.Name -like "*ja*" }}
if ($voices) {{
    $speech.SelectVoice($voices[0].Name)
}}
$text = Get-Content -Path "{txt_path}" -Encoding UTF8 -Raw
$speech.SetOutputToWaveFile("{output_path}")
$speech.Speak($text)
$speech.Dispose()
if (Test-Path "{output_path}") {{
    if ((Get-Item "{output_path}").Length -gt {min_expected_size}) {{
        Write-Output "OK"
    }} else {{
        Write-Output "TOO_SMALL"
    }}
}} else {{
    Write-Output "FILE_NOT_FOUND"
}}
'''

        try:
            with open(ps1_path, "w", encoding="utf-8-sig") as f:
                f.write(script)

            result = subprocess.run(
                ["powershell", "-ExecutionPolicy", "Bypass", "-File", ps1_path],
                capture_output=True, timeout=120,
            )

            if "OK" in (result.stdout.decode("utf-8", errors="replace") if result.stdout else ""):
                if os.path.exists(output_path) and os.path.getsize(output_path) > min_expected_size:
                    return EngineResult(success=True, output_path=output_path)
                return EngineResult(success=False, output_path=output_path, error="Output file too small")
            return EngineResult(success=False, output_path=output_path, error="SAPI failed")

        except subprocess.TimeoutExpired:
            return EngineResult(success=False, output_path=output_path, error="SAPI timeout")
        except Exception as e:
            return EngineResult(success=False, output_path=output_path, error=str(e))
        finally:
            for p in [ps1_path, txt_path]:
                try:
                    if os.path.exists(p):
                        os.unlink(p)
                except Exception:
                    pass


class PiperEngine(TTSEngine):
    """Piper TTS engine - high quality offline neural TTS."""

    @property
    def name(self) -> str:
        return "Piper TTS"

    @property
    def quality(self) -> str:
        return "high"

    def is_available(self) -> bool:
        return PIPER_EXE.exists() and any(PIPER_MODEL_DIR.glob("*.onnx"))

    def _find_model(self) -> str | None:
        if not PIPER_MODEL_DIR.exists():
            return None
        models = list(PIPER_MODEL_DIR.glob("ja_JP*.onnx"))
        if not models:
            models = list(PIPER_MODEL_DIR.glob("*.onnx"))
        return str(models[0]) if models else None

    async def generate(self, text: str, output_path: str) -> EngineResult:
        if not self.is_available():
            return EngineResult(success=False, output_path=output_path, error="Piper not installed")

        model = self._find_model()
        if not model:
            return EngineResult(success=False, output_path=output_path, error="No Piper model found")

        clean_text = text.replace("\n", " ").replace("\r", " ").strip()
        if len(clean_text) > 500:
            clean_text = clean_text[:497] + "..."

        # Piper expects text via stdin
        try:
            result = subprocess.run(
                [str(PIPER_EXE), "--model", model, "--output_file", output_path],
                input=clean_text.encode("utf-8"),
                capture_output=True,
                timeout=120,
            )
            if result.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 100:
                return EngineResult(success=True, output_path=output_path)
            return EngineResult(
                success=False,
                output_path=output_path,
                error=(result.stderr.decode("utf-8", errors="replace") if result.stderr else "Piper failed"),
            )
        except subprocess.TimeoutExpired:
            return EngineResult(success=False, output_path=output_path, error="Piper timeout")
        except Exception as e:
            return EngineResult(success=False, output_path=output_path, error=str(e))


def get_tts_engine(prefer: str = "auto") -> TTSEngine:
    """Factory function: return the best available TTS engine."""
    piper = PiperEngine()
    sapi = SAPIEngine()

    if prefer == "piper" and piper.is_available():
        return piper
    if prefer == "auto":
        if piper.is_available():
            return piper
        return sapi
    return sapi
