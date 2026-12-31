"""Lyxel Pro Editor: local, creator-authorized video analysis and rendering."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any


def _run(args: list[str]) -> str:
    proc = subprocess.run(args, capture_output=True, text=True, check=False)
    if proc.returncode:
        raise RuntimeError((proc.stderr or proc.stdout or "Command failed")[-3000:])
    return proc.stdout


def probe_video(video_path: str) -> dict[str, Any]:
    path = Path(video_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"No existe el vídeo: {path}")
    if not shutil.which("ffprobe"):
        raise RuntimeError("FFprobe no está instalado. Instala FFmpeg.")
    raw = _run([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration,size:stream=codec_type,width,height",
        "-of", "json", str(path),
    ])
    data = json.loads(raw)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    return {
        "path": str(path),
        "duration_seconds": float(data.get("format", {}).get("duration", 0)),
        "size_bytes": int(data.get("format", {}).get("size", 0)),
        "width": video.get("width"),
        "height": video.get("height"),
    }


def _transcribe(video_path: str, model_size: str = "tiny", language: str = "es") -> list[dict[str, Any]]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "Falta faster-whisper. Instálalo con: pip install faster-whisper"
        ) from exc
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _info = model.transcribe(
        str(Path(video_path).expanduser().resolve()),
        language=language or None,
        vad_filter=True,
        word_timestamps=False,
    )
    return [
        {"start": float(s.start), "end": float(s.end), "text": s.text.strip()}
        for s in segments if s.text.strip()
    ]


_HYPE = re.compile(
    r"\b(no puede ser|incre[ií]ble|brutal|[ée]pico|gan[eé]|victoria|"
    r"perd[ií]|imposible|[úu]ltimo|cuidado|espera|wow|vamos|"
    r"what|no way|insane|crazy|clutch|win|lost|kill|bro)\b",
    re.IGNORECASE,
)


def _score_window(segments: list[dict[str, Any]], start: float, end: float) -> tuple[float, str]:
    chosen = [s for s in segments if s["end"] > start and s["start"] < end]
    text = " ".join(s["text"] for s in chosen)
    words = re.findall(r"\w+", text.lower())
    if not words:
        return 0.0, text
    density = min(len(words) / max(end - start, 1) / 2.8, 1.0)
    excitement = min(len(_HYPE.findall(text)) / 3, 1.0)
    punctuation = min((text.count("!") + text.count("?")) / 5, 1.0)
    score = round(100 * (0.48 * density + 0.37 * excitement + 0.15 * punctuation), 1)
    return score, text


def analyze_video(
    video_path: str,
    clip_seconds: int = 35,
    model_size: str = "tiny",
    language: str = "es",
    top_n: int = 8,
) -> dict[str, Any]:
    info = probe_video(video_path)
    if info["duration_seconds"] <= 0:
        raise RuntimeError("No se pudo detectar la duración del vídeo.")
    segments = _transcribe(video_path, model_size=model_size, language=language)
    if not segments:
        return {"video": info, "transcript": [], "highlights": [], "note": "No se detectó voz."}
    length = max(12, min(int(clip_seconds), 90))
    duration = info["duration_seconds"]
    step = max(5, length // 4)
    candidates = []
    start = 0.0
    while start < duration:
        end = min(start + length, duration)
        if end - start >= 10:
            score, excerpt = _score_window(segments, start, end)
            if score > 0:
                candidates.append({
                    "start": round(start, 2), "end": round(end, 2),
                    "duration": round(end - start, 2), "score": score,
                    "transcript_excerpt": excerpt[:700],
                })
        start += step
    candidates.sort(key=lambda x: x["score"], reverse=True)
    selected = []
    for item in candidates:
        # Avoid returning near-identical overlapping moments.
        if all(item["end"] <= old["start"] or item["start"] >= old["end"] for old in selected):
            selected.append(item)
        if len(selected) >= max(1, min(int(top_n), 30)):
            break
    return {
        "video": info,
        "transcript": segments,
        "highlights": sorted(selected, key=lambda x: x["start"]),
        "ranking_method": "Whisper transcript + speech density + excitement keywords + punctuation; review before publishing.",
    }


def _write_srt(segments: list[dict[str, Any]], start: float, end: float, target: Path) -> bool:
    chosen = [s for s in segments if s["end"] > start and s["start"] < end]
    if not chosen:
        return False

    def stamp(value: float) -> str:
        ms = max(0, int(round(value * 1000)))
        h, ms = divmod(ms, 3_600_000)
        m, ms = divmod(ms, 60_000)
        sec, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{sec:02},{ms:03}"

    lines = []
    for idx, seg in enumerate(chosen, 1):
        a = max(0, seg["start"] - start)
        b = min(end - start, seg["end"] - start)
        text = re.sub(r"\s+", " ", seg["text"]).strip()
        lines.extend([str(idx), f"{stamp(a)} --> {stamp(max(a + 0.2, b))}", text, ""])
    target.write_text("\n".join(lines), encoding="utf-8")
    return True


def render_clip(
    video_path: str,
    output_path: str,
    start_seconds: float,
    duration_seconds: float = 35,
    transcript: list[dict[str, Any]] | None = None,
    width: int = 1080,
    height: int = 1920,
) -> dict[str, Any]:
    info = probe_video(video_path)
    source = Path(info["path"])
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg no está instalado.")
    start = max(0.0, float(start_seconds))
    duration = max(5.0, min(float(duration_seconds), 180.0, info["duration_seconds"] - start))
    if duration <= 0:
        raise ValueError("El inicio del clip está después del final del vídeo.")
    out = Path(output_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    srt = out.with_suffix(".srt")
    filters = [
        f"scale={int(width)}:{int(height)}:force_original_aspect_ratio=increase",
        f"crop={int(width)}:{int(height)}",
    ]
    has_subs = bool(transcript) and _write_srt(transcript or [], start, start + duration, srt)
    if has_subs:
        escaped = str(srt).replace("\\", "\\\\").replace(":", r"\:").replace("'", r"\'")
        filters.append(
            "subtitles='" + escaped +
            "':force_style='FontName=Arial,FontSize=18,PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=1,"
            "Alignment=2,MarginV=150'"
        )
    _run([
        "ffmpeg", "-y", "-ss", str(start), "-i", str(source),
        "-t", str(duration), "-vf", ",".join(filters),
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
        str(out),
    ])
    return {
        "ok": True, "output": str(out), "duration_seconds": duration,
        "resolution": f"{width}x{height}", "subtitles_burned_in": has_subs,
        "subtitle_file": str(srt) if has_subs else None,
    }


def auto_edit_video(
    video_path: str,
    output_dir: str,
    clip_seconds: int = 35,
    top_n: int = 5,
    model_size: str = "tiny",
    language: str = "es",
) -> dict[str, Any]:
    """Analyze once, then render the top non-overlapping moments as vertical MP4 files."""
    result = analyze_video(
        video_path, clip_seconds=clip_seconds, model_size=model_size,
        language=language, top_n=top_n,
    )
    folder = Path(output_dir).expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    exports = []
    for index, moment in enumerate(result.get("highlights", []), 1):
        target = folder / f"lyxel_clip_{index:02d}_{int(moment['start'])}s.mp4"
        rendered = render_clip(
            video_path, str(target), moment["start"], moment["duration"],
            transcript=result.get("transcript", []),
        )
        exports.append({**moment, **rendered})
    return {
        "ok": True,
        "video": result.get("video"),
        "ranking_method": result.get("ranking_method"),
        "exported_count": len(exports),
        "exports": exports,
        "note": "Revisa los clips antes de publicarlos; la puntuación es orientativa.",
    }
