"""Bounded audio intake: container signature validation only.

This module never decodes, transcodes, stores, or transcribes audio bytes, and
never invokes a network service. Full codec validation requires a decoder and
is intentionally out of scope for this milestone.
"""

from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath
from typing import Literal

from starlette.datastructures import UploadFile

from ..api.errors import api_error

MAX_AUDIO_BYTES = 4 * 1024 * 1024
MIN_AUDIO_BYTES = 64
SNIFF_BYTES = 64 * 1024
READ_CHUNK = 64 * 1024

AudioFormat = Literal["wav", "mp3", "ogg", "flac", "m4a", "webm"]

FORMAT_EXTENSIONS: dict[AudioFormat, frozenset[str]] = {
    "wav": frozenset({".wav"}),
    "mp3": frozenset({".mp3"}),
    "ogg": frozenset({".ogg", ".oga", ".opus"}),
    "flac": frozenset({".flac"}),
    "m4a": frozenset({".m4a", ".mp4"}),
    "webm": frozenset({".webm"}),
}
FORMAT_MIMES: dict[AudioFormat, frozenset[str]] = {
    "wav": frozenset({"audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave"}),
    "mp3": frozenset({"audio/mpeg", "audio/mp3"}),
    "ogg": frozenset({"audio/ogg", "application/ogg", "audio/opus"}),
    "flac": frozenset({"audio/flac", "audio/x-flac"}),
    "m4a": frozenset({"audio/mp4", "audio/x-m4a", "audio/m4a"}),
    "webm": frozenset({"audio/webm", "video/webm"}),
}
ALLOWED_MIMES = frozenset().union(*FORMAT_MIMES.values())
MP4_AUDIO_BRANDS = frozenset({b"M4A ", b"M4B ", b"mp41", b"mp42", b"isom", b"iso2"})


@dataclass(frozen=True)
class AudioValidation:
    format: AudioFormat
    size_bytes: int


def _is_mpeg_frame(head: bytes) -> bool:
    if len(head) < 4 or head[0] != 0xFF or (head[1] & 0xE0) != 0xE0:
        return False
    version = (head[1] >> 3) & 0x03
    layer = (head[1] >> 1) & 0x03
    bitrate_index = (head[2] >> 4) & 0x0F
    sample_rate_index = (head[2] >> 2) & 0x03
    return version != 1 and layer != 0 and bitrate_index not in (0, 15) and sample_rate_index != 3


def detect_audio_format(head: bytes) -> AudioFormat | None:
    """Identify a supported audio container from its leading bytes."""
    if len(head) < 4:
        return None
    if head.startswith(b"RIFF") and head[8:12] == b"WAVE" and b"fmt " in head[:4096]:
        return "wav"
    if head.startswith(b"ID3") and len(head) >= 10 and head[3] != 0xFF and all(b < 0x80 for b in head[6:10]):
        return "mp3"
    if _is_mpeg_frame(head):
        return "mp3"
    if (
        head.startswith(b"OggS")
        and len(head) >= 28
        and head[4] == 0
        and any(marker in head[:256] for marker in (b"OpusHead", b"\x01vorbis", b"\x7fFLAC"))
    ):
        return "ogg"
    if head.startswith(b"fLaC"):
        return "flac"
    if len(head) >= 12 and head[4:8] == b"ftyp" and head[8:12] in MP4_AUDIO_BRANDS:
        return "m4a"
    if (
        head.startswith(b"\x1a\x45\xdf\xa3")
        and b"webm" in head[:128]
        and any(codec in head[:512] for codec in (b"A_OPUS", b"A_VORBIS", b"V_VP8", b"V_VP9", b"V_AV1"))
    ):
        return "webm"
    return None


async def validate_audio_upload(upload: UploadFile) -> AudioValidation:
    """Check container signature, extension/MIME agreement, and byte bounds.

    Only the first SNIFF_BYTES are retained; the rest is read in bounded chunks
    and discarded. No filename or audio sample is echoed in the result.
    """
    mime = (upload.content_type or "").split(";", 1)[0].strip().lower()
    if mime and mime != "application/octet-stream" and mime not in ALLOWED_MIMES:
        raise api_error(422, "audio_unsupported")

    head = await upload.read(SNIFF_BYTES)
    if not head:
        raise api_error(422, "audio_empty")
    kind = detect_audio_format(head)
    if kind is None:
        raise api_error(422, "audio_unsupported")

    extension = PurePosixPath(PureWindowsPath(upload.filename or "").name).suffix.lower()
    if extension not in FORMAT_EXTENSIONS[kind]:
        raise api_error(422, "audio_unsupported")
    if mime and mime != "application/octet-stream" and mime not in FORMAT_MIMES[kind]:
        raise api_error(422, "audio_unsupported")

    size = len(head)
    while size <= MAX_AUDIO_BYTES:
        chunk = await upload.read(READ_CHUNK)
        if not chunk:
            break
        size += len(chunk)
    if size > MAX_AUDIO_BYTES:
        raise api_error(422, "audio_too_large")
    if size < MIN_AUDIO_BYTES:
        raise api_error(422, "audio_empty")
    return AudioValidation(format=kind, size_bytes=size)
