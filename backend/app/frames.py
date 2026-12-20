"""ffmpeg / PyAV media utilities: duration probing, audio extraction, and keyframes."""
import re
import shutil
import subprocess
from pathlib import Path

OFFSETS = (-1.0, 0.0, 2.0)  # t-1s, t, t+2s


def get_ffmpeg_exe() -> str | None:
    """Return system ffmpeg or the bundled imageio-ffmpeg binary."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def ffmpeg_available() -> bool:
    return get_ffmpeg_exe() is not None


def has_video_stream(media_path: Path) -> bool:
    """Detect whether the uploaded/recorded media actually contains a video track."""
    try:
        import av

        with av.open(str(media_path)) as container:
            return len(container.streams.video) > 0
    except Exception:
        ext = media_path.suffix.lower()
        if ext in (".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac", ".opus"):
            return False
        return True


def probe_duration(media_path: Path) -> float:
    """Probe duration in seconds via PyAV, ffprobe, or ffmpeg stderr fallback."""
    try:
        import av

        with av.open(str(media_path)) as container:
            if container.duration:
                return float(container.duration / av.time_base)
            for s in container.streams:
                if s.duration and s.time_base:
                    return float(s.duration * s.time_base)
    except Exception:
        pass

    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        r = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(media_path)],
            capture_output=True,
            text=True,
        )
        try:
            return float(r.stdout.strip())
        except ValueError:
            pass

    exe = get_ffmpeg_exe()
    if exe:
        r = subprocess.run([exe, "-i", str(media_path)], capture_output=True, text=True)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr or "")
        if m:
            return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return 0.0


def extract_audio_wav(media_path: Path, wav_path: Path) -> Path:
    """Convert any video or audio container into 16kHz mono WAV for speech recognition."""
    exe = get_ffmpeg_exe()
    if not exe:
        raise RuntimeError("ffmpeg binary is not available on this system")
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            exe,
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(media_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "wav",
            str(wav_path),
        ],
        check=True,
    )
    return wav_path


def extract_frames(
    video_path: Path,
    timestamp: float,
    out_dir: Path,
    prefix: str,
    duration: float | None = None,
) -> list[Path]:
    exe = get_ffmpeg_exe()
    if not exe:
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for k, off in enumerate(OFFSETS, 1):
        t = max(0.0, timestamp + off)
        if duration is not None and duration > 0.2:
            t = min(t, max(0.0, duration - 0.1))
        dest = out_dir / f"{prefix}_{k}.jpg"
        try:
            subprocess.run(
                [
                    exe,
                    "-y",
                    "-loglevel",
                    "error",
                    "-ss",
                    f"{t:.2f}",
                    "-i",
                    str(video_path),
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=640:-2",
                    "-q:v",
                    "4",
                    str(dest),
                ],
                check=True,
            )
            if dest.exists() and dest.stat().st_size > 0:
                out.append(dest)
        except Exception:
            continue
    return out
