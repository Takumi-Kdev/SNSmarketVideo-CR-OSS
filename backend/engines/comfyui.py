import json
import urllib.request
import urllib.error
import os
from .base import EngineResult


class ComfyUIThumbnailGenerator:
    """Generate thumbnails using ComfyUI API."""

    @property
    def name(self) -> str:
        return "ComfyUI Thumbnail"

    def is_available(self) -> bool:
        from ..config import get_comfyui_path_config
        path = get_comfyui_path_config()
        return bool(path and os.path.isdir(path))

    async def generate(self, prompt: str, output_path: str) -> EngineResult:
        from ..config import get_comfyui_path_config
        comfy_path = get_comfyui_path_config()
        if not comfy_path:
            return EngineResult(success=False, output_path=output_path, error="ComfyUI path not configured")

        api_url = "http://127.0.0.1:8188/prompt"
        workflow = self._build_workflow(prompt, output_path)

        try:
            body = json.dumps({"prompt": workflow}).encode("utf-8")
            req = urllib.request.Request(api_url, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read())
                if result.get("prompt_id"):
                    return EngineResult(
                        success=True,
                        output_path=output_path,
                        metadata={"prompt_id": result["prompt_id"]},
                    )
            return EngineResult(success=False, output_path=output_path, error="No prompt_id returned")
        except urllib.error.URLError as e:
            return EngineResult(success=False, output_path=output_path, error=f"ComfyUI not running: {str(e)}")
        except Exception as e:
            return EngineResult(success=False, output_path=output_path, error=str(e))

    def _build_workflow(self, prompt: str, output_path: str) -> dict:
        return {
            "3": {
                "class_type": "KSampler",
                "inputs": {
                    "seed": 42,
                    "steps": 20,
                    "cfg": 7,
                    "sampler_name": "euler",
                    "scheduler": "normal",
                    "denoise": 1,
                    "model": ["4", 0],
                    "positive": ["6", 0],
                    "negative": ["7", 0],
                    "latent_image": ["5", 0],
                },
            },
            "4": {
                "class_type": "CheckpointLoaderSimple",
                "inputs": {"ckpt_name": "sd_xl_base_1.0.safetensors"},
            },
            "5": {
                "class_type": "EmptyLatentImage",
                "inputs": {"width": 512, "height": 512, "batch_size": 1},
            },
            "6": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": f"thumbnail, {prompt}, high quality, vibrant", "clip": ["4", 1]},
            },
            "7": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": "blurry, low quality, text, watermark", "clip": ["4", 1]},
            },
            "8": {
                "class_type": "VAEDecode",
                "inputs": {"samples": ["3", 0], "vae": ["4", 2]},
            },
            "9": {
                "class_type": "SaveImage",
                "inputs": {"filename_prefix": "thumbnail", "images": ["8", 0]},
            },
        }
