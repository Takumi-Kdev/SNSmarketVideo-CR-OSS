import os
import subprocess
from .base import MusicGenerator, EngineResult
from ..tools import TOOLS_DIR


class MusicGenEngine(MusicGenerator):
    @property
    def name(self) -> str:
        return "MusicGen"

    def is_available(self) -> bool:
        try:
            import audiocraft
            return True
        except ImportError:
            return False

    async def generate(
        self,
        description: str,
        duration_seconds: float,
        output_path: str,
    ) -> EngineResult:
        if not self.is_available():
            return EngineResult(success=False, output_path=output_path, error="MusicGen not installed")

        try:
            import torch
            from audiocraft.models import MusicGen as _MusicGenModel
            from audiocraft.data.audio import audio_write

            device = "cpu"
            model = _MusicGenModel.get_pretrained("facebook/musicgen-small", device=device)
            model.set_generation_params(duration=duration_seconds)

            wav = model.generate([description], progress=False)

            audio_write(
                output_path.replace(".wav", ""),
                wav[0].cpu(),
                model.sample_rate,
                strategy="loudness",
                loudness_compressor=True,
            )

            actual_output = output_path.replace(".wav", "") + ".wav"
            if os.path.exists(actual_output):
                return EngineResult(success=True, output_path=actual_output)
            return EngineResult(success=False, output_path=output_path, error="Output file not found")

        except ImportError as e:
            return EngineResult(success=False, output_path=output_path, error=f"Import error: {str(e)}")
        except Exception as e:
            return EngineResult(success=False, output_path=output_path, error=str(e))
