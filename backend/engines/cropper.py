import os
import subprocess
import json
from pathlib import Path
from datetime import datetime
from .base import EngineResult


class VideoCropper:
    """Convert horizontal videos to vertical (9:16) short format using smart cropping."""

    @staticmethod
    def is_available() -> bool:
        from ..tools import get_ffmpeg_path
        return get_ffmpeg_path() is not None

    @staticmethod
    async def analyze_video(input_path: str) -> dict:
        """Analyze a video: resolution, duration, detect regions of interest."""
        from ..tools import get_ffprobe_path, get_ffmpeg_path

        ffprobe = get_ffprobe_path()
        info = {
            "width": 1920,
            "height": 1080,
            "duration": 10.0,
            "fps": 30,
            "hasaudio": True,
            "codec": "h264",
        }

        if ffprobe and os.path.exists(input_path):
            try:
                # Get resolution
                r = subprocess.run(
                    [ffprobe, "-v", "error", "-select_streams", "v:0",
                     "-show_entries", "stream=width,height,r_frame_rate,duration,codec_name",
                     "-of", "json", input_path],
                    capture_output=True, timeout=15,
                )
                if r.returncode == 0:
                    data = json.loads(r.stdout.decode("utf-8", errors="replace"))
                    streams = data.get("streams", [])
                    if streams:
                        s = streams[0]
                        info["width"] = s.get("width", 1920)
                        info["height"] = s.get("height", 1080)
                        info["codec"] = s.get("codec_name", "h264")
                        fps_str = s.get("r_frame_rate", "30/1")
                        if "/" in fps_str:
                            num, den = fps_str.split("/")
                            info["fps"] = round(int(num) / int(den)) if int(den) else 30
                        dur = s.get("duration") or data.get("format", {}).get("duration")
                        if dur:
                            info["duration"] = float(dur)

                # Check audio
                r2 = subprocess.run(
                    [ffprobe, "-v", "error", "-select_streams", "a:0",
                     "-show_entries", "stream=codec_type", "-of", "csv", input_path],
                    capture_output=True, timeout=10,
                )
                info["hasaudio"] = "audio" in (r2.stdout.decode("utf-8", errors="replace") if r2.stdout else "")

            except Exception:
                pass

        return info

    @staticmethod
    async def detect_roi(input_path: str, width: int, height: int, duration: float) -> dict:
        """Detect Region of Interest using scene analysis and face detection."""
        roi = {
            "x": max(0, (width - height * 9 // 16) // 2),
            "y": 0,
            "w": height * 9 // 16,
            "h": height,
            "method": "center",
        }

        # Ensure crop area doesn't exceed video bounds
        if roi["x"] + roi["w"] > width:
            roi["x"] = max(0, width - roi["w"])
        if roi["w"] > width:
            roi["w"] = width
            roi["x"] = 0

        # Try OpenCV face detection at sample points
        try:
            import cv2
            cap = cv2.VideoCapture(input_path)
            if cap.isOpened():
                face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
                face_positions = []
                sample_count = min(10, max(3, int(duration / 2)))
                for i in range(sample_count):
                    t = i * duration / sample_count
                    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
                    ret, frame = cap.read()
                    if ret and frame is not None and frame.size > 0:
                        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                        faces = face_cascade.detectMultiScale(gray, 1.1, 3)
                        for (fx, fy, fw, fh) in faces:
                            face_positions.append((fx + fw // 2, fy + fh // 2))
                cap.release()

                if face_positions:
                    avg_x = sum(p[0] for p in face_positions) / len(face_positions)
                    avg_y = sum(p[1] for p in face_positions) / len(face_positions)
                    crop_w = height * 9 // 16
                    crop_x = max(0, min(width - crop_w, int(avg_x - crop_w // 2)))
                    roi = {"x": crop_x, "y": 0, "w": crop_w, "h": height, "method": "face_detection"}
        except ImportError:
            pass
        except Exception:
            pass

        return roi

    @staticmethod
    async def convert(
        input_path: str,
        output_dir: str,
        roi: dict | None = None,
        add_text: str | None = None,
        bgm_path: str | None = None,
    ) -> EngineResult:
        """Convert horizontal video to vertical short video."""
        from ..tools import get_ffmpeg_path

        ffmpeg = get_ffmpeg_path()
        if not ffmpeg:
            return EngineResult(success=False, output_path="", error="FFmpeg not found")

        os.makedirs(output_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(output_dir, f"short_{ts}.mp4")

        # Analyze video
        info = await VideoCropper.analyze_video(input_path)
        if roi is None:
            roi = await VideoCropper.detect_roi(input_path, info["width"], info["height"], info["duration"])

        target_w = 1080
        target_h = 1920

        vf_parts = [
            f"crop={roi['w']}:{roi['h']}:{roi['x']}:{roi['y']}",
            f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase",
            f"crop={target_w}:{target_h}",
        ]

        # Add text overlay if specified
        if add_text:
            clean_text = add_text.replace("\n", " ").replace("'", "'\\\\''")[:100]
            from ..tools import get_font_path
            font = get_font_path()
            font_part = f"fontfile='{font}':" if font else ""
            vf_parts.append(
                f"drawtext={font_part}fontsize=32:fontcolor=white:bordercolor=black@0.5:borderw=2:"
                f"x=(w-text_w)/2:y=h-th-60:text='{clean_text}'"
            )

        vf_chain = ",".join(vf_parts)

        cmd = [
            ffmpeg,
            "-i", input_path,
            "-vf", vf_chain,
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
        ]

        if bgm_path and os.path.exists(bgm_path):
            cmd += ["-i", bgm_path, "-c:a", "aac", "-b:a", "128k", "-shortest", "-map", "0:v:0", "-map", "1:a:0"]
        elif info.get("hasaudio"):
            cmd += ["-c:a", "aac", "-b:a", "128k"]
        else:
            cmd += ["-an"]

        cmd += ["-y", output_path]

        try:
            result = subprocess.run(cmd, capture_output=True, timeout=300)
            if result.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                return EngineResult(
                    success=True,
                    output_path=output_path,
                    metadata={"roi": roi, "size_bytes": os.path.getsize(output_path)},
                )
            stderr = result.stderr.decode("utf-8", errors="replace") if result.stderr else ""
            return EngineResult(success=False, output_path=output_path, error=stderr[:500])
        except subprocess.TimeoutExpired:
            return EngineResult(success=False, output_path=output_path, error="Conversion timeout")
        except Exception as e:
            return EngineResult(success=False, output_path=output_path, error=str(e))
