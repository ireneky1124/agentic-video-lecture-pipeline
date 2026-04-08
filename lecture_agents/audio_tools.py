"""Modular TTS: OpenAI, gTTS (Google), or edge-tts (Microsoft). Merges chunked audio."""

from __future__ import annotations

import asyncio
import io
import os
import shutil
import subprocess
from abc import ABC, abstractmethod
from pathlib import Path


def _prime_ffmpeg_on_path() -> None:
    if shutil.which("ffmpeg"):
        return
    try:
        import imageio_ffmpeg as iof

        d = str(Path(iof.get_ffmpeg_exe()).parent)
        os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
    except Exception:
        pass


_prime_ffmpeg_on_path()
from pydub import AudioSegment

from lecture_agents import config
from lecture_agents.utils import ensure_dir
from lecture_agents.video_tools import ffmpeg_executable

_ff = ffmpeg_executable()
AudioSegment.converter = _ff
AudioSegment.ffmpeg = _ff


class TTSProvider(ABC):
    @abstractmethod
    def synthesize(self, text: str, out_mp3: Path) -> None:
        pass


class OpenAITTSProvider(TTSProvider):
    def __init__(self, voice: str = "alloy") -> None:
        from openai import OpenAI

        key = config.openai_api_key()
        if not key:
            raise RuntimeError("OPENAI_API_KEY is required for tts_provider=openai.")
        self._client = OpenAI(api_key=key)
        self._voice = voice

    def synthesize(self, text: str, out_mp3: Path) -> None:
        ensure_dir(out_mp3.parent)
        text = text.strip()
        if not text:
            silent = AudioSegment.silent(duration=500)
            silent.export(out_mp3.as_posix(), format="mp3")
            return
        chunks = _split_text_for_tts(text, max_chars=4000)
        if len(chunks) == 1:
            response = self._client.audio.speech.create(
                model="tts-1",
                voice=self._voice,
                input=chunks[0],
            )
            out_mp3.write_bytes(response.content)
            return
        segments: list[AudioSegment] = []
        for part in chunks:
            response = self._client.audio.speech.create(
                model="tts-1",
                voice=self._voice,
                input=part,
            )
            seg = AudioSegment.from_file(io.BytesIO(response.content), format="mp3")
            segments.append(seg)
        merged = segments[0]
        for seg in segments[1:]:
            merged += seg
        merged.export(out_mp3.as_posix(), format="mp3")


class GTTSSProvider(TTSProvider):
    """Offline-friendly via Google Translate TTS (no API key; network required)."""

    def __init__(self, lang: str = "en") -> None:
        self._lang = lang

    def synthesize(self, text: str, out_mp3: Path) -> None:
        from gtts import gTTS

        ensure_dir(out_mp3.parent)
        text = text.strip()
        if not text:
            silent = AudioSegment.silent(duration=500)
            silent.export(out_mp3.as_posix(), format="mp3")
            return
        chunks = _split_text_for_tts(text, max_chars=3000)
        if len(chunks) == 1:
            tts = gTTS(text=chunks[0], lang=self._lang)
            tts.save(out_mp3.as_posix())
            return
        segments: list[AudioSegment] = []
        for part in chunks:
            buf = io.BytesIO()
            gTTS(text=part, lang=self._lang).write_to_fp(buf)
            buf.seek(0)
            segments.append(AudioSegment.from_file(buf, format="mp3"))
        merged = segments[0]
        for seg in segments[1:]:
            merged += seg
        merged.export(out_mp3.as_posix(), format="mp3")


class EdgeTTSProvider(TTSProvider):
    """Microsoft Edge neural voices via edge-tts."""

    def __init__(self, voice: str = "en-US-GuyNeural") -> None:
        self._voice = voice

    def synthesize(self, text: str, out_mp3: Path) -> None:
        import edge_tts

        ensure_dir(out_mp3.parent)
        text = text.strip()
        if not text:
            silent = AudioSegment.silent(duration=500)
            silent.export(out_mp3.as_posix(), format="mp3")
            return

        async def _run() -> bytes:
            communicate = edge_tts.Communicate(text, self._voice)
            chunks: list[bytes] = []
            async for ev in communicate.stream():
                if ev["type"] == "audio":
                    chunks.append(ev["data"])
            return b"".join(chunks)

        audio_bytes = asyncio.run(_run())
        tmp = out_mp3.with_suffix(".tmp.mp3")
        tmp.write_bytes(audio_bytes)
        if ffmpeg_available():
            _ffmpeg_reencode_to_mp3(tmp, out_mp3)
            tmp.unlink(missing_ok=True)
        else:
            tmp.replace(out_mp3)

        if out_mp3.stat().st_size < 100:
            seg = AudioSegment.from_file(io.BytesIO(audio_bytes), format="mp3")
            seg.export(out_mp3.as_posix(), format="mp3")


def _split_text_for_tts(text: str, max_chars: int) -> list[str]:
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return [text]
    parts: list[str] = []
    current: list[str] = []
    length = 0
    for sentence in _rough_sentences(text):
        if length + len(sentence) + 1 > max_chars and current:
            parts.append(" ".join(current))
            current = [sentence]
            length = len(sentence)
        else:
            current.append(sentence)
            length += len(sentence) + 1
    if current:
        parts.append(" ".join(current))
    return parts


def _rough_sentences(text: str) -> list[str]:
    out: list[str] = []
    buf = ""
    for ch in text:
        buf += ch
        if ch in ".!?" and len(buf) > 2:
            out.append(buf.strip())
            buf = ""
    if buf.strip():
        out.append(buf.strip())
    if not out:
        return [text]
    return out


def ffmpeg_available() -> bool:
    if shutil.which("ffmpeg") is not None:
        return True
    try:
        import imageio_ffmpeg  # noqa: F401

        ffmpeg_executable()
        return True
    except Exception:
        return False


def _ffmpeg_reencode_to_mp3(src: Path, dst: Path) -> None:
    ff = ffmpeg_executable()
    cmd = [
        ff,
        "-y",
        "-i",
        src.as_posix(),
        "-c:a",
        "libmp3lame",
        "-q:a",
        "2",
        dst.as_posix(),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def get_tts_provider(name: str) -> TTSProvider:
    n = name.lower().strip()
    if n == "openai":
        return OpenAITTSProvider()
    if n == "gtts":
        return GTTSSProvider()
    if n == "edge":
        return EdgeTTSProvider()
    raise ValueError(f"Unknown tts_provider: {name}. Use 'openai', 'gtts', or 'edge'.")
