"""Input security, filename sanitization, MIME/magic byte sniffing, and safe temp files."""

from __future__ import annotations

import posixpath
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Generator, Optional, Union

from observox.config.logging_config import get_logger
from observox.core.exceptions import ValidationError

logger = get_logger("observox.utils.security")

# Safe filename regex: only alphanumeric, hyphen, underscore, and dot
SAFE_FILENAME_RE = re.compile(r"^[a-zA-Z0-9_.-]+$")
RESERVED_WINDOWS_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}

# Magic signatures
MAGIC_SIGNATURES = {
    "mp4": [b"ftyp"],
    "avi": [b"RIFF"],
    "mov": [b"ftyp", b"moov", b"wide", b"mdat"],
    "wav": [b"RIFF"],
    "mp3": [b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"],
    "flac": [b"fLaC"],
    "ogg": [b"OggS"],
}


def sanitize_filename(filename: str, max_length: int = 100) -> str:
    """Sanitize user-supplied filename to prevent path traversal and injection.

    Args:
        filename: Untrusted raw filename from client or upload.
        max_length: Maximum allowed length for the sanitized name.

    Returns:
        str: Safe, sanitized basename.

    Raises:
        ValidationError: If the filename is empty, malformed, or reserved.
    """
    if not filename or not isinstance(filename, str) or not filename.strip():
        raise ValidationError("Filename cannot be empty.")

    # Strip both POSIX (/) and Windows (\) directory separators consistently across OSes
    normalized = filename.replace("\\", "/")
    base = posixpath.basename(normalized).strip()

    # Disallow reserved Windows device names
    name_root = Path(base).stem.upper()
    if name_root in RESERVED_WINDOWS_NAMES:
        base = f"safe_{base}"

    # Replace spaces and dangerous characters with underscores
    cleaned = re.sub(r"[^a-zA-Z0-9_.-]", "_", base)

    # Disallow hidden files or purely dots
    if cleaned.startswith("."):
        cleaned = f"file_{cleaned.lstrip('.')}"
    if not cleaned or cleaned.replace(".", "") == "":
        cleaned = "unnamed_file"

    # Truncate while preserving extension if possible
    if len(cleaned) > max_length:
        p = Path(cleaned)
        ext = p.suffix[:10]
        stem = p.stem[: max_length - len(ext)]
        cleaned = f"{stem}{ext}"

    return cleaned


def validate_file_size(file_bytes_or_len: Union[bytes, int], max_bytes: int) -> None:
    """Validate that file content or length does not exceed maximum byte limit.

    Args:
        file_bytes_or_len: Raw bytes object or file size integer in bytes.
        max_bytes: Maximum allowed byte size.

    Raises:
        ValidationError: If file size exceeds max_bytes.
    """
    size = len(file_bytes_or_len) if isinstance(file_bytes_or_len, bytes) else file_bytes_or_len
    if size > max_bytes:
        mb_actual = round(size / (1024 * 1024), 1)
        mb_max = round(max_bytes / (1024 * 1024), 1)
        raise ValidationError(f"File size ({mb_actual} MB) exceeds maximum allowed limit ({mb_max} MB).")


def validate_file_magic_bytes(header_bytes: bytes, file_extension: str) -> bool:
    """Verify that file header bytes match expected MIME/container magic numbers.

    Args:
        header_bytes: Leading 64 bytes of the file.
        file_extension: Declared file extension (e.g. '.mp4', '.wav', '.csv').

    Returns:
        bool: True if signature is valid.

    Raises:
        ValidationError: If magic bytes contradict declared format.
    """
    ext = file_extension.lower().lstrip(".")
    if not header_bytes:
        raise ValidationError("Uploaded file is empty (0 bytes).")

    # CSV / Text Validation: must be valid text, cannot contain binary NUL bytes
    if ext == "csv":
        if b"\x00" in header_bytes:
            raise ValidationError("CSV file contains binary NUL bytes; malformed or non-text content.")
        try:
            header_bytes.decode("utf-8")
        except UnicodeDecodeError:
            try:
                header_bytes.decode("latin-1")
            except Exception:
                raise ValidationError("CSV file is not valid UTF-8 or ASCII encoded text.") from None
        return True

    # Audio & Video Container Magic Byte Validation
    if ext in MAGIC_SIGNATURES:
        signatures = MAGIC_SIGNATURES[ext]
        # MP4: 'ftyp' typically occurs at offset 4 to 8
        if ext == "mp4":
            if b"ftyp" in header_bytes[:32]:
                return True
            raise ValidationError("Invalid MP4 video container header: 'ftyp' box missing.")

        # AVI: 'RIFF' at 0, 'AVI ' at 8
        if ext == "avi":
            if header_bytes.startswith(b"RIFF") and b"AVI " in header_bytes[:16]:
                return True
            raise ValidationError("Invalid AVI video header: 'RIFF' or 'AVI ' identifier missing.")

        # WAV: 'RIFF' at 0, 'WAVE' at 8
        if ext == "wav":
            if header_bytes.startswith(b"RIFF") and b"WAVE" in header_bytes[:16]:
                return True
            raise ValidationError("Invalid WAV audio header: 'RIFF' or 'WAVE' identifier missing.")

        # Generic signature check for other formats (MP3, FLAC, OGG, MOV)
        if any(sig in header_bytes[:32] for sig in signatures):
            return True
        raise ValidationError(f"Header magic bytes do not match expected signature for '{ext}'.")

    return True


@contextmanager
def SafeTemporaryFile(
    suffix: str = "",
    prefix: str = "tmp_obs_",
    dir: Optional[Union[Path, str]] = None,
) -> Generator[Path, None, None]:
    """Provide an auto-deleting temporary file path with guaranteed cleanup.

    Args:
        suffix: File extension suffix (e.g. '.wav', '.mp4').
        prefix: Filename prefix.
        dir: Target directory; defaults to OS tempdir.

    Yields:
        Path: Path to temporary file. Guaranteed unlinked on context exit.
    """
    dir_str = str(dir) if dir else None
    tmp = NamedTemporaryFile(delete=False, suffix=suffix, prefix=prefix, dir=dir_str)
    tmp_path = Path(tmp.name)
    tmp.close()

    try:
        yield tmp_path
    finally:
        tmp_path.unlink(missing_ok=True)


def save_uploaded_file_chunked(
    uploaded_file: Any,
    target_path: Path,
    file_extension: str,
    max_bytes: int,
    chunk_size: int = 1024 * 1024,
) -> int:
    """Stream an uploaded file to target_path in fixed chunks while enforcing size and magic-byte rules.

    Avoids loading huge media uploads completely into memory at once.
    """
    declared_size = getattr(uploaded_file, "size", None)
    if isinstance(declared_size, int) and declared_size > max_bytes:
        validate_file_size(declared_size, max_bytes)

    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    total_written = 0
    first_chunk = b""

    try:
        with open(target_path, "wb") as out_f:
            while True:
                chunk = uploaded_file.read(chunk_size)
                if not chunk:
                    break
                if not first_chunk:
                    first_chunk = chunk[:64]
                    validate_file_magic_bytes(first_chunk, file_extension)
                total_written += len(chunk)
                if total_written > max_bytes:
                    validate_file_size(total_written, max_bytes)
                out_f.write(chunk)

        if total_written == 0:
            raise ValidationError("Uploaded file is empty (0 bytes).")
    except Exception:
        target_path.unlink(missing_ok=True)
        raise

    return total_written

