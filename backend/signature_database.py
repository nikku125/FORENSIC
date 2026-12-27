"""File signature database for signature-based file carving."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FileSignature:
    name: str
    category: str
    extension: str
    header: bytes
    footer: bytes | None = None
    max_size_bytes: int = 50 * 1024 * 1024  # 50 MiB default cap


SIGNATURES: tuple[FileSignature, ...] = (
    FileSignature("JPEG Image", "image", ".jpg", b"\xff\xd8\xff", b"\xff\xd9", 25 * 1024 * 1024),
    FileSignature("PNG Image", "image", ".png", b"\x89PNG\r\n\x1a\n", b"IEND\xaeB`\x82", 25 * 1024 * 1024),
    FileSignature("GIF Image", "image", ".gif", b"GIF89a", b"\x00;", 20 * 1024 * 1024),
    FileSignature("GIF Image (87a)", "image", ".gif", b"GIF87a", b"\x00;", 20 * 1024 * 1024),
    FileSignature("BMP Image", "image", ".bmp", b"BM", None, 25 * 1024 * 1024),
    FileSignature("PDF Document", "document", ".pdf", b"%PDF-", b"%%EOF", 100 * 1024 * 1024),
    FileSignature("ZIP / OOXML Archive", "archive", ".zip", b"PK\x03\x04", b"PK\x05\x06", 200 * 1024 * 1024),
    FileSignature("7-Zip Archive", "archive", ".7z", b"7z\xbc\xaf\x27\x1c", None, 200 * 1024 * 1024),
    FileSignature("RAR Archive", "archive", ".rar", b"Rar!\x1a\x07\x00", None, 200 * 1024 * 1024),
    FileSignature("WAV Audio", "audio", ".wav", b"RIFF", None, 100 * 1024 * 1024),
    FileSignature("MP3 Audio (ID3)", "audio", ".mp3", b"ID3", None, 50 * 1024 * 1024),
    FileSignature("MP4 Video", "video", ".mp4", b"ftyp", None, 32 * 1024 * 1024 * 1024),
    FileSignature("MKV / WebM Video", "video", ".mkv", b"\x1a\x45\xdf\xa3", None, 32 * 1024 * 1024 * 1024),
    FileSignature("AVI Video", "video", ".avi", b"RIFF", None, 32 * 1024 * 1024 * 1024),
)


def get_signatures(extensions: set[str] | None = None) -> list[FileSignature]:
    """Return all signatures, optionally filtered by extension (e.g. {'.jpg', '.pdf'})."""
    if not extensions:
        return list(SIGNATURES)
    norm = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in extensions}
    return [s for s in SIGNATURES if s.extension in norm]
