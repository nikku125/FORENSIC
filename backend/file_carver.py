"""Optimized signature-based file carver for RAW forensic images with bounded memory."""

from __future__ import annotations

import struct
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from backend.duplicate_detector import DuplicateDetector
from backend.file_validator import validate_recovered_file
from backend.signature_database import FileSignature, get_signatures
from utils.hash_utils import sha256_file
from utils.logger import get_logger
from utils.safe_paths import resolve_safe_output_path

logger = get_logger("file_carver")

DEFAULT_CARVE_CHUNK = 8 * 1024 * 1024  # 8 MiB sequential read buffer
HEADER_OVERLAP = 64  # bytes kept across chunk boundaries
_PROGRESS_INTERVAL = 0.25  # emit UI progress every ~250 ms


@dataclass(frozen=True)
class CarvedFileRecord:
    filename: str
    output_path: str
    category: str
    extension: str
    source_offset_bytes: int
    size_bytes: int
    sha256: str
    validation_status: str
    validation_detail: str
    is_duplicate: bool = False


_MP4_BRANDS = {
    b"isom": ".mp4", b"iso2": ".mp4", b"mp41": ".mp4", b"mp42": ".mp4",
    b"avc1": ".mp4", b"M4V ": ".m4v", b"qt  ": ".mov", b"3gp4": ".3gp",
    b"3gp5": ".3gp", b"3gp6": ".3gp", b"MSNV": ".mp4", b"f4v ": ".mp4",
    b"mp71": ".mp4", b"dash": ".mp4", b"mmp4": ".mp4", b"iso5": ".mp4",
    b"iso6": ".mp4",
}
_ISOBMFF_BOXES = {
    b"ftyp", b"moov", b"mdat", b"free", b"skip", b"wide", b"uuid",
    b"meta", b"pnot", b"udta", b"moof", b"sidx", b"pdin", b"meco",
    b"mfra", b"styp", b"prft", b"emsg", b"ipro", b"sinf", b"schm",
}


def _read_ebml_vint(data: bytes, pos: int) -> tuple[int, int] | None:
    """Decode an EBML variable-size integer (VINT) at `pos`. Returns (value, length)."""
    if pos >= len(data):
        return None
    first = data[pos]
    if first == 0:
        return None
    mask = 0x80
    length = 1
    while length <= 8 and not (first & mask):
        mask >>= 1
        length += 1
    if length > 8 or pos + length > len(data):
        return None
    val = first & (mask - 1)
    for i in range(1, length):
        val = (val << 8) | data[pos + i]
    # All value bits set means unknown/streaming size
    if val == (1 << (7 * length)) - 1:
        return -1, length
    return val, length


def _detect_ebml_video_size(src_file, abs_offset: int, total_size: int) -> tuple[str, int] | None:
    """Parse EBML header + Matroska/WebM Segment element to compute exact file size (64-bit safe)."""
    if abs_offset + 64 > total_size:
        return None
    src_file.seek(abs_offset)
    hdr = src_file.read(256)
    if len(hdr) < 32 or hdr[0:4] != b"\x1a\x45\xdf\xa3":
        return None
    vint = _read_ebml_vint(hdr, 4)
    if vint is None or vint[0] <= 0 or vint[0] > 1024:
        return None
    ebml_hdr_end = 4 + vint[1] + vint[0]
    if ebml_hdr_end + 5 > len(hdr):
        return None
    ebml_body = hdr[4 + vint[1] : ebml_hdr_end]
    if b"webm" in ebml_body:
        ext = ".webm"
    elif b"matroska" in ebml_body:
        ext = ".mkv"
    else:
        return None
    if hdr[ebml_hdr_end : ebml_hdr_end + 4] != b"\x18\x53\x80\x67":
        logger.debug("EBML %s at offset %d rejected: missing Segment ID after header", ext, abs_offset)
        return None
    seg_vint = _read_ebml_vint(hdr, ebml_hdr_end + 4)
    if seg_vint is None or seg_vint[0] <= 0:
        logger.debug("EBML %s at offset %d rejected: unknown/invalid Segment size", ext, abs_offset)
        return None
    seg_data_offset = ebml_hdr_end + 4 + seg_vint[1]
    total_len = seg_data_offset + seg_vint[0]
    if abs_offset + total_len > total_size:
        logger.debug(
            "EBML %s at offset %d truncated: declared %d bytes exceeds image end",
            ext, abs_offset, total_len,
        )
        return None
    if total_len < 1024:
        return None
    return ext, total_len


def _stream_copy_range(src_file, abs_offset: int, size_bytes: int, out_path: Path) -> str:
    """Stream `size_bytes` from `src_file` to `out_path` in 4 MiB chunks and return SHA-256."""
    import hashlib

    h = hashlib.sha256()
    remaining = size_bytes
    src_file.seek(abs_offset)
    with open(out_path, "wb", buffering=4 * 1024 * 1024) as out_f:
        while remaining > 0:
            chunk = src_file.read(min(4 * 1024 * 1024, remaining))
            if not chunk:
                break
            out_f.write(chunk)
            h.update(chunk)
            remaining -= len(chunk)
    return h.hexdigest()


def _detect_isobmff_size(src_file, abs_offset: int, total_size: int) -> tuple[str, int] | None:
    """Walk top-level ISOBMFF (MP4/MOV/M4V/3GP) boxes to compute exact file size (64-bit safe)."""
    if abs_offset + 12 > total_size:
        return None
    src_file.seek(abs_offset)
    hdr = src_file.read(16)
    if len(hdr) < 12 or hdr[4:8] != b"ftyp":
        return None
    brand = hdr[8:12]
    ext = _MP4_BRANDS.get(brand)
    if ext is None:
        return None

    pos = abs_offset
    box_count = 0
    while pos + 8 <= total_size and box_count < 256:
        src_file.seek(pos)
        bh = src_file.read(16)
        if len(bh) < 8:
            break
        bsize = struct.unpack_from(">I", bh, 0)[0]
        btype = bh[4:8]
        if btype not in _ISOBMFF_BOXES:
            break
        if bsize == 1:
            if len(bh) < 16:
                break
            bsize = struct.unpack_from(">Q", bh, 8)[0]
        elif bsize == 0:
            break
        if bsize < 8 or pos + bsize > total_size:
            break
        pos += bsize
        box_count += 1

    length = pos - abs_offset
    if box_count >= 1 and length >= 64:
        return ext, min(length, total_size - abs_offset)
    return None


def carve_raw_image(
    source_image_path: str | Path,
    destination_dir: str | Path,
    *,
    extensions: set[str] | None = None,
    chunk_size: int = DEFAULT_CARVE_CHUNK,
    skip_duplicates: bool = False,
    progress_cb: Callable[[int, int, int], None] | None = None,
    on_file_carved: Callable[[CarvedFileRecord], None] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> list[CarvedFileRecord]:
    """Scan a RAW image sequentially in bounded 8 MiB chunks and carve valid files.

    Avoids redundant 200 MiB re-reads on false-positive headers inside video streams
    by searching for footers directly inside the already-loaded chunk buffer first.
    """
    src = Path(source_image_path)
    dest = Path(destination_dir)
    dest.mkdir(parents=True, exist_ok=True)
    sigs: list[FileSignature] = [s for s in get_signatures(extensions) if s.footer]
    total_size = src.stat().st_size
    dup_detector = DuplicateDetector()
    records: list[CarvedFileRecord] = []
    counter = 0
    last_emit = 0.0

    with open(src, "rb", buffering=min(chunk_size, 8 * 1024 * 1024)) as f:
        offset = 0
        while offset < total_size:
            if cancel_check and cancel_check():
                break

            f.seek(offset)
            buf = f.read(chunk_size)
            if not buf:
                break
            buf_len = len(buf)

            # Container-aware video carving (MP4 / MOV / M4V / 3GP) — 64-bit safe, streaming
            if extensions is None or any(e in extensions for e in (".mp4", ".mov", ".m4v", ".3gp")):
                vpos = 0
                while vpos < buf_len:
                    if cancel_check and cancel_check():
                        return records
                    ftyp_idx = buf.find(b"ftyp", vpos)
                    if ftyp_idx == -1:
                        break
                    if ftyp_idx < 4:
                        vpos = ftyp_idx + 4
                        continue
                    abs_voff = offset + ftyp_idx - 4
                    info = _detect_isobmff_size(f, abs_voff, total_size)
                    if info is None:
                        vpos = ftyp_idx + 4
                        continue
                    vext, vlen = info
                    counter += 1
                    vname = f"recovered_video_{counter:04d}{vext}"
                    vout = resolve_safe_output_path(dest, vname, rename_on_conflict=True)
                    vdigest = _stream_copy_range(f, abs_voff, vlen, vout)
                    is_dup, vdigest, _ = dup_detector.register_or_find(vout, vdigest)
                    if is_dup and skip_duplicates:
                        vout.unlink(missing_ok=True)
                    else:
                        vrec = CarvedFileRecord(
                            filename=vout.name,
                            output_path=str(vout),
                            category="video",
                            extension=vext,
                            source_offset_bytes=abs_voff,
                            size_bytes=vlen,
                            sha256=vdigest,
                            validation_status="Container parsed (ISOBMFF)",
                            validation_detail="Top-level MP4/MOV/M4V/3GP box chain validated.",
                            is_duplicate=is_dup,
                        )
                        records.append(vrec)
                        if on_file_carved:
                            on_file_carved(vrec)
                    # Advance past the entire carved video box chain
                    vpos = max(ftyp_idx + 4, (ftyp_idx - 4) + vlen)

            # Container-aware MKV / WebM (EBML) video carving — 64-bit safe, streaming
            if extensions is None or any(e in extensions for e in (".mkv", ".webm")):
                mpos = 0
                while mpos < buf_len:
                    if cancel_check and cancel_check():
                        return records
                    ebml_idx = buf.find(b"\x1a\x45\xdf\xa3", mpos)
                    if ebml_idx == -1:
                        break
                    abs_moff = offset + ebml_idx
                    minfo = _detect_ebml_video_size(f, abs_moff, total_size)
                    if minfo is None:
                        mpos = ebml_idx + 4
                        continue
                    mext, mlen = minfo
                    counter += 1
                    mname = f"recovered_video_{counter:04d}{mext}"
                    mout = resolve_safe_output_path(dest, mname, rename_on_conflict=True)
                    mdigest = _stream_copy_range(f, abs_moff, mlen, mout)
                    is_dup, mdigest, _ = dup_detector.register_or_find(mout, mdigest)
                    if is_dup and skip_duplicates:
                        mout.unlink(missing_ok=True)
                    else:
                        mrec = CarvedFileRecord(
                            filename=mout.name,
                            output_path=str(mout),
                            category="video",
                            extension=mext,
                            source_offset_bytes=abs_moff,
                            size_bytes=mlen,
                            sha256=mdigest,
                            validation_status="Container parsed (EBML)",
                            validation_detail="Matroska/WebM EBML header and Segment size validated.",
                            is_duplicate=is_dup,
                        )
                        records.append(mrec)
                        if on_file_carved:
                            on_file_carved(mrec)
                    mpos = max(ebml_idx + 4, ebml_idx + mlen)

            # AVI video detection (RIFF <size:u32_le> AVI )
            if extensions is None or ".avi" in extensions:
                apos = 0
                while apos < buf_len:
                    if cancel_check and cancel_check():
                        return records
                    riff_idx = buf.find(b"RIFF", apos)
                    if riff_idx == -1 or riff_idx + 24 > buf_len:
                        break
                    if buf[riff_idx + 8 : riff_idx + 12] != b"AVI ":
                        apos = riff_idx + 4
                        continue
                    # Reject ASCII string tables (e.g. "RIFF....AVI LIST\x00...") by requiring LIST + hdrl
                    if buf[riff_idx + 12 : riff_idx + 16] != b"LIST" or buf[riff_idx + 20 : riff_idx + 24] != b"hdrl":
                        logger.debug("AVI candidate at offset %d rejected: missing LIST/hdrl header", offset + riff_idx)
                        apos = riff_idx + 4
                        continue
                    avi_size = struct.unpack_from("<I", buf, riff_idx + 4)[0] + 8
                    abs_aoff = offset + riff_idx
                    if avi_size < 1024 or abs_aoff + avi_size > total_size:
                        logger.debug("AVI candidate at offset %d rejected: invalid/truncated size %d", abs_aoff, avi_size)
                        apos = riff_idx + 4
                        continue
                    counter += 1
                    aname = f"recovered_video_{counter:04d}.avi"
                    aout = resolve_safe_output_path(dest, aname, rename_on_conflict=True)
                    adigest = _stream_copy_range(f, abs_aoff, avi_size, aout)
                    is_dup, adigest, _ = dup_detector.register_or_find(aout, adigest)
                    if is_dup and skip_duplicates:
                        aout.unlink(missing_ok=True)
                    else:
                        arec = CarvedFileRecord(
                            filename=aout.name,
                            output_path=str(aout),
                            category="video",
                            extension=".avi",
                            source_offset_bytes=abs_aoff,
                            size_bytes=avi_size,
                            sha256=adigest,
                            validation_status="Container parsed (AVI)",
                            validation_detail="RIFF AVI header size validated.",
                            is_duplicate=is_dup,
                        )
                        records.append(arec)
                        if on_file_carved:
                            on_file_carved(arec)
                    apos = max(riff_idx + 4, riff_idx + avi_size)

            for sig in sigs:
                search_pos = 0
                header_len = len(sig.header)
                footer_len = len(sig.footer)  # type: ignore[arg-type]
                while search_pos < buf_len:
                    if cancel_check and cancel_check():
                        return records
                    idx = buf.find(sig.header, search_pos)
                    if idx == -1:
                        break
                    abs_offset = offset + idx

                    # Fast path: find footer inside the already-loaded buffer (zero extra disk I/O!)
                    foot_idx = buf.find(sig.footer, idx + header_len)  # type: ignore[arg-type]
                    if foot_idx == -1:
                        # No footer inside this 8 MiB chunk — advance past header to prevent stalls
                        search_pos = idx + header_len
                        continue

                    end_in_buf = foot_idx + footer_len
                    if sig.extension == ".zip" and end_in_buf + 18 <= buf_len:
                        end_in_buf += 18
                    if end_in_buf - idx > sig.max_size_bytes:
                        search_pos = idx + header_len
                        continue

                    payload = buf[idx:end_in_buf]
                    counter += 1
                    fname = f"recovered_{sig.category}_{counter:04d}{sig.extension}"
                    out_path = resolve_safe_output_path(dest, fname, rename_on_conflict=True)
                    out_path.write_bytes(payload)

                    val = validate_recovered_file(out_path)
                    if val.status == "Corrupted":
                        # Remove obvious false-positive matches inside binary/video streams
                        out_path.unlink(missing_ok=True)
                        counter -= 1
                        search_pos = idx + header_len
                        continue

                    if val.detected_extension and val.detected_extension != sig.extension:
                        renamed = resolve_safe_output_path(
                            dest,
                            f"recovered_{sig.category}_{counter:04d}{val.detected_extension}",
                            rename_on_conflict=True,
                        )
                        out_path.rename(renamed)
                        out_path = renamed

                    digest = sha256_file(out_path)
                    is_dup, digest, _ = dup_detector.register_or_find(out_path, digest)
                    if is_dup and skip_duplicates:
                        out_path.unlink(missing_ok=True)
                        search_pos = end_in_buf
                        continue

                    rec = CarvedFileRecord(
                        filename=out_path.name,
                        output_path=str(out_path),
                        category=sig.category,
                        extension=out_path.suffix.lower(),
                        source_offset_bytes=abs_offset,
                        size_bytes=len(payload),
                        sha256=digest,
                        validation_status=val.status,
                        validation_detail=val.detail,
                        is_duplicate=is_dup,
                    )
                    records.append(rec)
                    if on_file_carved:
                        on_file_carved(rec)
                    # Advance past the carved file to avoid nested re-scanning
                    search_pos = max(idx + header_len, end_in_buf)

            next_offset = offset + buf_len
            if next_offset >= total_size:
                break
            offset = max(offset + 1, next_offset - HEADER_OVERLAP)

            now = time.monotonic()
            if progress_cb and (now - last_emit) >= _PROGRESS_INTERVAL:
                last_emit = now
                progress_cb(min(offset, total_size), total_size, len(records))

    if progress_cb:
        progress_cb(total_size, total_size, len(records))
    return records
