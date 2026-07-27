import os
import json
import subprocess
import tempfile
from pathlib import Path
from datetime import datetime
from .base import EngineResult
from ..tools import get_ffmpeg_path as _ffmpeg, get_ffprobe_path as _ffprobe


class SmartCropper:
    """Content-aware horizontal-to-vertical video converter."""

    @staticmethod
    def is_available() -> bool:
        return _ffmpeg() is not None and _ffprobe() is not None

    @staticmethod
    async def analyze(input_path: str) -> dict:
        """Deep analysis of video content: scenes, motion, faces, highlights."""
        ffprobe = _ffprobe()
        ffmpeg = _ffmpeg()
        if not ffprobe or not ffmpeg or not os.path.exists(input_path):
            return {"error": "FFmpeg/FFprobe not available or file not found"}

        info = _get_video_info(ffprobe, input_path)
        scenes = _detect_scenes(ffmpeg, input_path)
        motion = _analyze_motion(ffmpeg, input_path, info.get("duration", 60))
        highlights = _extract_highlights(scenes, motion, info)

        return {
            "info": info,
            "scenes": scenes,
            "motion": motion,
            "highlights": highlights,
            "recommended_clips": highlights[:5],
        }

    @staticmethod
    async def convert_to_shorts(
        input_path: str,
        output_dir: str,
        clips: list[dict],
        add_text: str = "",
        track_face: bool = True,
    ) -> dict:
        """Convert selected clips to vertical short videos."""
        ffmpeg_cmd = _ffmpeg()
        if not ffmpeg_cmd:
            return {"error": "FFmpeg not available"}

        os.makedirs(output_dir, exist_ok=True)
        results = []

        for i, clip in enumerate(clips):
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(output_dir, f"short_{i}_{ts}.mp4")
            start = clip.get("start", 0)
            duration = min(clip.get("duration", 30), 60)
            score = clip.get("score", 0)

            # Build crop: track center of interest
            roi = clip.get("roi", {})
            target_w, target_h = 1080, 1920

            vf_parts = [
                f"crop={roi.get('w', target_w)}:{roi.get('h', target_h)}:{roi.get('x', 0)}:{roi.get('y', 0)}",
                f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase",
                f"crop={target_w}:{target_h}",
            ]

            if add_text:
                clean = add_text.replace("'", "'\\\\''")[:80]
                from .tools import get_font_path
                font = get_font_path()
                fp = f"fontfile='{font}':" if font else ""
                vf_parts.append(f"drawtext={fp}fontsize=32:fontcolor=white:bordercolor=black@0.5:borderw=2:x=(w-text_w)/2:y=h-th-60:text='{clean}'")

            vf = ",".join(vf_parts)

            cmd = [
                ffmpeg_cmd,
                "-ss", str(start),
                "-t", str(duration),
                "-i", input_path,
                "-vf", vf,
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "128k",
                "-movflags", "+faststart",
                "-y", output_path,
            ]

            try:
                r = subprocess.run(cmd, capture_output=True, timeout=120)
                if r.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                    results.append({
                        "index": i,
                        "output": output_path,
                        "start": start,
                        "duration": duration,
                        "score": score,
                        "size_bytes": os.path.getsize(output_path),
                    })
            except Exception:
                continue

        return {
            "clips_generated": len(results),
            "outputs": results,
            "output_dir": output_dir,
        }


def _get_video_info(ffprobe: str, path: str) -> dict:
    info = {"width": 1920, "height": 1080, "duration": 60, "fps": 30, "hasaudio": True}
    try:
        r = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height,duration,r_frame_rate",
             "-of", "json", path],
            capture_output=True, timeout=10,
        )
        if r.returncode == 0:
            data = json.loads(r.stdout)
            s = data.get("streams", [{}])[0]
            info["width"] = s.get("width", 1920)
            info["height"] = s.get("height", 1080)
            dur = s.get("duration") or data.get("format", {}).get("duration", 60)
            info["duration"] = float(dur) if dur else 60
            fps = s.get("r_frame_rate", "30/1")
            if "/" in fps:
                num, den = fps.split("/")
                info["fps"] = round(int(num) / int(den)) if int(den) else 30
        r2 = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv", path],
            capture_output=True, timeout=5,
        )
        info["hasaudio"] = "audio" in (r2.stdout.decode("utf-8", errors="replace") if r2.stdout else "")
    except Exception:
        pass
    return info


def _detect_scenes(ffmpeg: str, path: str) -> list[dict]:
    """Detect scene changes using FFmpeg's scene detection filter."""
    scenes = []
    try:
        output_file = tempfile.NamedTemporaryFile(suffix=".txt", delete=False)
        output_file.close()

        r = subprocess.run(
            [ffmpeg, "-i", path,
             "-vf", "select='gt(scene\\,0.3)',showinfo",
             "-vsync", "vfr", "-f", "null", "-"],
            capture_output=True, timeout=60,
        )
        stderr = r.stderr.decode("utf-8", errors="replace") if r.stderr else ""

        # Parse scene change times from stderr
        import re
        pts_times = []
        for match in re.finditer(r'pts_time:([\d.]+)', stderr):
            pts_times.append(float(match.group(1)))

        for i, t in enumerate(pts_times):
            scenes.append({
                "index": i,
                "time": round(t, 2),
                "label": f"シーン {i+1}",
            })

        try:
            os.unlink(output_file.name)
        except Exception:
            pass
    except Exception:
        pass

    # Ensure at least first scene at time 0
    if not scenes or scenes[0]["time"] > 1:
        scenes.insert(0, {"index": 0, "time": 0, "label": "開始"})

    return scenes


def _analyze_motion(ffmpeg: str, path: str, duration: float) -> list[dict]:
    """Analyze motion levels throughout the video."""
    motion_data = []
    sample_interval = max(1, int(duration / 30))
    samples = min(30, int(duration))

    for i in range(samples):
        t = i * sample_interval
        try:
            r = subprocess.run(
                [ffmpeg, "-ss", str(t), "-i", path,
                 "-vf", "select='gte(n\\,0)',signalstats=stat=all",
                 "-vframes", "1", "-f", "null", "-"],
                capture_output=True, timeout=10,
            )
            stderr = r.stderr.decode("utf-8", errors="replace") if r.stderr else ""

            # Estimate motion from encoding complexity
            import re
            bitrate_match = re.search(r'bitrate=\s*([\d.]+)kbits/s', stderr)
            motion_level = 50
            if bitrate_match:
                bitrate = float(bitrate_match.group(1))
                motion_level = min(100, int(bitrate / 20))

            motion_data.append({
                "time": t,
                "motion_level": motion_level,
            })
        except Exception:
            motion_data.append({"time": t, "motion_level": 30})

    return motion_data


def _extract_highlights(scenes: list[dict], motion: list[dict], info: dict) -> list[dict]:
    """Extract the most interesting clips (highlights) from the video."""
    duration = info.get("duration", 60)
    width = info.get("width", 1920)
    height = info.get("height", 1080)

    highlights = []

    # Method 1: Use scene boundaries + motion peaks
    for i, scene in enumerate(scenes):
        start = scene["time"]
        end = scenes[i + 1]["time"] if i + 1 < len(scenes) else min(start + 30, duration)
        scene_dur = end - start

        if scene_dur < 3:
            continue

        # Find peak motion in this scene
        scene_motion = [m for m in motion if start <= m["time"] <= end]
        avg_motion = sum(m["motion_level"] for m in scene_motion) / max(len(scene_motion), 1)

        # Calculate crop ROI (center 9:16 portion)
        crop_w = height * 9 // 16
        crop_x = max(0, (width - crop_w) // 2)

        # Score based on duration appropriateness and motion
        score = 0
        if 15 <= scene_dur <= 60:
            score += 30
        elif 5 <= scene_dur < 15:
            score += 15
        elif scene_dur > 60:
            score += 5

        score += min(40, avg_motion * 0.4)
        score = min(100, score)

        highlights.append({
            "start": round(start, 2),
            "duration": round(min(scene_dur, 60), 2),
            "end": round(end, 2),
            "motion_avg": round(avg_motion, 1),
            "score": round(score, 1),
            "label": scene.get("label", f"区間 {i+1}"),
            "roi": {"x": crop_x, "y": 0, "w": crop_w, "h": height},
        })

    # If only 1 highlight, add more with sliding window
    if len(highlights) <= 1 and duration > 15:
        window = min(30, duration / 3)
        step = window / 2
        t = 0
        while t + window <= duration:
            crop_w = height * 9 // 16
            mid_motion = [m for m in motion if t <= m["time"] <= t + window]
            avg_m = sum(m["motion_level"] for m in mid_motion) / max(len(mid_motion), 1)
            highlights.append({
                "start": round(t, 2),
                "duration": round(window, 2),
                "end": round(t + window, 2),
                "motion_avg": round(avg_m, 1),
                "score": round(min(100, 20 + avg_m * 0.6), 1),
                "label": f"区間 {t:.0f}s-{t+window:.0f}s",
                "roi": {"x": max(0, (width - crop_w) // 2), "y": 0, "w": crop_w, "h": height},
            })
            t += step

    # Sort by score descending
    highlights.sort(key=lambda h: h["score"], reverse=True)
    return highlights[:8]
