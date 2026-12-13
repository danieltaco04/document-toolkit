"""Video -> audio with ffmpeg (bundled via the imageio-ffmpeg pip package).

Unlike the other toolkit modules this works on file PATHS, not bytes:
ffmpeg streams from disk to disk, so a 10 GB video uses as little memory
as a 10 MB one.
"""

import re
import subprocess
from pathlib import Path
from typing import Callable

VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv", ".flv",
              ".mpg", ".mpeg", ".3gp", ".ts", ".mts")

# format -> (ffmpeg encoder, file extension, uses bitrate?)
FORMATS = {
    "mp3": ("libmp3lame", ".mp3", True),
    "m4a": ("aac", ".m4a", True),
    "wav": ("pcm_s16le", ".wav", False),
    "flac": ("flac", ".flac", False),
    "ogg": ("libvorbis", ".ogg", True),
    "opus": ("libopus", ".opus", True),
}
# "original" copies the audio stream untouched: instant, no quality loss
COPY_EXT = {"aac": ".m4a", "mp3": ".mp3", "opus": ".opus", "vorbis": ".ogg",
            "flac": ".flac", "alac": ".m4a", "ac3": ".ac3", "eac3": ".eac3"}
BITRATES = ["96k", "128k", "192k", "256k", "320k"]


def ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError) as e:
        raise RuntimeError("ffmpeg not found. Run: pip install imageio-ffmpeg") from e


def is_available() -> bool:
    try:
        ffmpeg_exe()
        return True
    except RuntimeError:
        return False


def _seconds(t: str | float | None) -> float | None:
    """'90', '1:30', '01:02:03.5' -> seconds."""
    if t is None or str(t).strip() == "":
        return None
    parts = str(t).strip().split(":")
    if len(parts) > 3:
        raise ValueError(f"Invalid time '{t}'. Use seconds, mm:ss or hh:mm:ss")
    try:
        total = 0.0
        for p in parts:
            total = total * 60 + float(p)
    except ValueError:
        raise ValueError(f"Invalid time '{t}'. Use seconds, mm:ss or hh:mm:ss") from None
    if total < 0:
        raise ValueError("Time can't be negative")
    return total


def fmt_time(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 3600}:{sec // 60 % 60:02d}:{sec % 60:02d}" if sec >= 3600 \
        else f"{sec // 60}:{sec % 60:02d}"


def probe(path: str | Path) -> dict:
    """Duration (seconds) and audio codec of a media file."""
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)],
                       capture_output=True, text=True, errors="replace")
    err = r.stderr
    dur = re.search(r"Duration: (\d+):(\d+):(\d+\.?\d*)", err)
    audio = re.search(r"Stream #\S+.*?: Audio: (\w+)", err)
    if "Invalid data" in err or (not dur and not audio):
        raise ValueError("This file isn't a readable video/audio file")
    return {
        "duration": int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3]) if dur else None,
        "audio_codec": audio[1] if audio else None,
    }


def output_ext(fmt: str, codec: str | None) -> str:
    if fmt == "original":
        return COPY_EXT.get(codec or "", ".m4a")
    return FORMATS[fmt][1]


def extract_audio(
    src: str | Path,
    dst: str | Path,
    fmt: str = "mp3",
    bitrate: str = "192k",
    start: str | None = None,
    end: str | None = None,
    mono: bool = False,
    progress: Callable[[float], None] | None = None,
) -> Path:
    """Extract the audio track of `src` into `dst`.

    fmt: "original" (copy, instant) or one of FORMATS.
    start/end: optional trim, e.g. "1:30" or "00:05:00".
    progress: optional callback receiving 0.0-1.0.
    """
    src, dst = Path(src), Path(dst)
    info = probe(src)
    if not info["audio_codec"]:
        raise ValueError("This video has no audio track")

    s, e = _seconds(start), _seconds(end)
    if s is not None and e is not None and e <= s:
        raise ValueError("End time must be after start time")
    duration = info["duration"] or 0
    if s is not None and duration and s >= duration:
        raise ValueError(f"Start time is past the end of the video ({fmt_time(duration)})")
    length = (min(e, duration) if e and duration else (e or duration)) - (s or 0)

    cmd = [ffmpeg_exe(), "-hide_banner", "-y", "-nostats", "-progress", "pipe:1"]
    if s is not None:
        cmd += ["-ss", str(s)]
    cmd += ["-i", str(src)]
    if e is not None:
        cmd += ["-t", str(e - (s or 0))]
    cmd += ["-vn", "-sn", "-dn", "-map", "0:a:0"]  # first audio track only

    if fmt == "original" and not mono:
        cmd += ["-c:a", "copy"]
        if info["audio_codec"] not in COPY_EXT:  # unusual codec -> safe fallback
            cmd[-1] = "aac"
    else:
        enc, _, uses_bitrate = FORMATS["m4a" if fmt == "original" else fmt]
        cmd += ["-c:a", enc]
        if uses_bitrate:
            cmd += ["-b:a", bitrate]
        if mono:
            cmd += ["-ac", "1"]
    cmd.append(str(dst))

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, errors="replace")
    for line in proc.stdout:
        if progress and length and line.startswith("out_time_us="):
            try:
                progress(min(1.0, int(line.split("=")[1]) / 1e6 / length))
            except ValueError:
                pass
    stderr = proc.stderr.read()
    if proc.wait() != 0:
        dst.unlink(missing_ok=True)
        tail = "\n".join(stderr.strip().splitlines()[-3:])
        raise RuntimeError(f"ffmpeg failed:\n{tail}")
    if progress:
        progress(1.0)
    return dst
