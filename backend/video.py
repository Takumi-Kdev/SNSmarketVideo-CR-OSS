import asyncio
import os
import subprocess
from pathlib import Path
from datetime import datetime
from .tools import get_ffmpeg_path, get_ffprobe_path, get_font_path
from .engines.tts import get_tts_engine
from .engines.encoder import get_best_encoder, get_encoder_params


async def generate_simple_video(
    workspace_id: str,
    texts: list[str],
    output_dir: str,
    add_log_func=None,
    tts_prefer: str = "auto",
):
    os.makedirs(output_dir, exist_ok=True)

    ffmpeg = get_ffmpeg_path()
    ffprobe = get_ffprobe_path()
    tts = get_tts_engine(tts_prefer)

    if not ffmpeg:
        if add_log_func:
            await add_log_func(workspace_id, "error", "システム", "FFmpegが見つかりません。セットアップ画面からインストールしてください。")
        return output_dir

    results = []
    for idx, text in enumerate(texts):
        if add_log_func:
            await add_log_func(workspace_id, "info", "編集者", f"動画 {idx+1}/{len(texts)} を生成中...")

        try:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            audio_path = os.path.join(output_dir, f"audio_{idx}_{ts}.wav")
            video_path = os.path.join(output_dir, f"output_{idx}_{ts}.mp4")

            tts_result = await tts.generate(text, audio_path)
            if not tts_result.success:
                if add_log_func:
                    await add_log_func(workspace_id, "warn", "編集者", f"TTS失敗({tts.name}): {tts_result.error}。無音で続行します。")
                audio_path = await _create_silent_audio(audio_path, ffmpeg)
            else:
                if add_log_func:
                    await add_log_func(workspace_id, "info", "編集者", f"音声生成完了 ({tts.name})")

            if add_log_func:
                await add_log_func(workspace_id, "info", "編集者", "動画を合成中...")

            ok = _render_video(ffmpeg, ffprobe, text, audio_path, video_path)

            if ok and os.path.exists(video_path) and os.path.getsize(video_path) > 0:
                results.append(video_path)
                if add_log_func:
                    size_mb = os.path.getsize(video_path) / 1024 / 1024
                    await add_log_func(workspace_id, "info", "編集者", f"動画 {idx+1}/{len(texts)} 生成完了 ({size_mb:.1f}MB)")
            else:
                if add_log_func:
                    await add_log_func(workspace_id, "error", "編集者", f"動画 {idx+1}/{len(texts)} の生成に失敗しました")

            try:
                if os.path.exists(audio_path):
                    os.unlink(audio_path)
            except Exception:
                pass

        except Exception as e:
            if add_log_func:
                await add_log_func(workspace_id, "error", "編集者", f"動画生成エラー: {str(e)}")

    return output_dir


async def _create_silent_audio(output_path: str, ffmpeg_path: str) -> str:
    """Create a silent WAV file as fallback."""
    subprocess.run(
        [ffmpeg_path, "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "3",
         "-acodec", "pcm_s16le", "-y", output_path],
        capture_output=True, timeout=30,
    )
    return output_path


def _render_video(ffmpeg: str, ffprobe: str | None, text: str, audio_path: str, output_path: str) -> bool:
    """Render MP4 video with text overlay and audio using FFmpeg."""
    duration = 5.0

    if ffprobe:
        try:
            result = subprocess.run(
                [ffprobe, "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", audio_path],
                capture_output=True, text=False, timeout=10,
            )
            stdout = result.stdout.decode("utf-8", errors="replace") if result.stdout else ""
            if result.returncode == 0 and stdout.strip():
                duration = float(stdout.strip()) + 0.5
        except Exception:
            pass

    duration = max(duration, 3.0)

    clean_text = text.replace("\n", " ").replace("\r", " ").strip()
    if len(clean_text) > 300:
        clean_text = clean_text[:297] + "..."

    # Write text to UTF-8 file for FFmpeg's textfile option (avoids CLI encoding issues)
    textfile_path = output_path.replace(".mp4", "_drawtext.txt")
    with open(textfile_path, "w", encoding="utf-8") as f:
        f.write(clean_text)

    # Escape Windows path for FFmpeg filter: replace \ with /, escape :
    escaped_textfile = textfile_path.replace("\\", "/").replace(":", "\\:")

    fontfile = get_font_path()
    escaped_fontfile = fontfile.replace("\\", "/").replace(":", "\\:") if fontfile else None

    vf_parts = [
        f"drawtext=fontsize=36",
        f"fontcolor=white@0.95",
        f"bordercolor=black@0.6",
        f"borderw=3",
        f"x=(w-text_w)/2",
        f"y=(h-text_h)/2",
        f"textfile='{escaped_textfile}'",
        f"line_spacing=12",
    ]
    if escaped_fontfile:
        vf_parts.insert(1, f"fontfile='{escaped_fontfile}'")

    drawtext = ":".join(vf_parts)

    cmd = [
        ffmpeg,
        "-f", "lavfi",
        "-i", f"color=c=0x1a1a2e:s=1080x1920:r=30:d={duration}",
        "-i", audio_path,
        "-vf", drawtext,
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        "-shortest",
        "-movflags", "+faststart",
        "-y",
        output_path,
    ]

    # Try AMF if available
    try:
        from .engines.encoder import check_amf_support
        if check_amf_support():
            cmd = [
                ffmpeg,
                "-f", "lavfi",
                "-i", f"color=c=0x1a1a2e:s=1080x1920:r=30:d={duration}",
                "-i", audio_path,
                "-vf", drawtext,
                "-c:v", "h264_amf",
                "-quality", "balanced",
                "-usage", "transcoding",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "128k",
                "-shortest",
                "-movflags", "+faststart",
                "-y",
                output_path,
            ]
    except Exception:
        pass

    try:
        result = subprocess.run(cmd, capture_output=True, text=False, timeout=120)
        if result.returncode == 0:
            return True
    except subprocess.TimeoutExpired:
        pass
    except Exception:
        pass
    finally:
        try:
            if os.path.exists(textfile_path):
                os.unlink(textfile_path)
        except Exception:
            pass

    return False
