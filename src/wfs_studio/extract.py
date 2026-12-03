"""Build and interpret wfs-extract command lines.

The runner reads an image and writes a folder. It does not modify the input.
"""

from __future__ import annotations

import os
import platform
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

CATALOG_BUILD_HINT = (
    "See the Windows catalog setup in README.md, or set WFS_CATALOG to wfs-catalog.exe."
    if sys.platform == "win32"
    else "From the checkout, run scripts/build-catalog.sh."
)


@dataclass(frozen=True)
class ExtractRequest:
    binary: Path
    input_path: Path
    image_type: str
    output_path: Path
    dump_path: str = "/"
    otp: Path | None = None
    seeprom: Path | None = None
    dump_usr_dir: bool = False


def build_args(request: ExtractRequest) -> list[str]:
    dump_path = request.dump_path.strip() or "/"
    args = [
        str(request.binary),
        "--input",
        str(request.input_path),
        "--type",
        request.image_type,
        "--output",
        str(request.output_path),
        "--dump-path",
        dump_path,
        "--verbose",
    ]
    if request.image_type != "plain" and request.otp is not None:
        args.extend(["--otp", str(request.otp)])
    if request.image_type == "usb" and request.seeprom is not None:
        args.extend(["--seeprom", str(request.seeprom)])
    if request.dump_usr_dir:
        args.append("--dump-usr-dir")
    return args


def format_command(args: list[str]) -> str:
    if platform.system() != "Windows":
        return shlex.join(args)

    def ps_literal(value: str) -> str:
        # PowerShell treats typographic single quotes as string delimiters too.
        return "'" + "".join(c * 2 if c in "'‘’‚‛" else c for c in value) + "'"

    program, *arguments = args
    # Pass the native command line as one string. This preserves trailing
    # backslashes in quoted paths even in Windows PowerShell 5.1.
    command = f"Start-Process -Wait -NoNewWindow -FilePath {ps_literal(program)}"
    if arguments:
        command += f" -ArgumentList {ps_literal(subprocess.list2cmdline(arguments))}"
    return command


@dataclass(frozen=True)
class CatalogRequest:
    """A metadata pass. The dump path is /usr/title, and only two files are written."""

    binary: Path
    input_path: Path
    image_type: str
    output_path: Path
    otp: Path | None = None
    seeprom: Path | None = None
    dump_usr_dir: bool = False


def build_catalog_args(request: CatalogRequest) -> list[str]:
    args = [
        str(request.binary),
        "--input",
        str(request.input_path),
        "--type",
        request.image_type,
        "--output",
        str(request.output_path),
    ]
    if request.image_type != "plain" and request.otp is not None:
        args.extend(["--otp", str(request.otp)])
    if request.image_type == "usb" and request.seeprom is not None:
        args.extend(["--seeprom", str(request.seeprom)])
    if request.dump_usr_dir:
        args.append("--dump-usr-dir")
    return args


def catalog_binary(root: Path) -> Path | None:
    """Return the built catalog tool, or ``WFS_CATALOG`` when that file is executable."""
    override = os.environ.get("WFS_CATALOG", "").strip()
    if override:
        path = Path(override).expanduser().resolve()
        if path.is_file() and os.access(path, os.X_OK):
            return path
        return None
    name = "wfs-catalog.exe" if platform.system() == "Windows" else "wfs-catalog"
    if getattr(sys, "frozen", False):
        candidate = Path(sys.executable).resolve().parent / name
    else:
        candidate = root / "native" / "wfs-catalog" / "build" / name
    if candidate.is_file() and os.access(candidate, os.X_OK):
        return candidate
    return None


def recovery_warning(dump_path: str, enabled: bool) -> str | None:
    if not enabled:
        return None
    trimmed = dump_path.strip().strip("/")
    if trimmed and trimmed != "usr" and not trimmed.startswith("usr/"):
        return "Recovery mode only dumps paths inside /usr."
    return None


_EXTRACT_BUFFER_LIMIT = 1_048_576


def append_extract_chunk(
    buffer: str,
    chunk: str,
    limit: int = _EXTRACT_BUFFER_LIMIT,
) -> tuple[str, list[str]]:
    """Append extractor output and return complete lines plus the leftover.

    The leftover stays within ``limit`` bytes. After a cut, bytes before the
    first newline are dropped so a split line is not parsed as a path.
    """
    combined = buffer + chunk
    if len(combined) > limit:
        combined = combined[-limit:]
        newline = combined.find("\n")
        if newline != -1:
            combined = combined[newline + 1 :]
    lines: list[str] = []
    while "\n" in combined:
        line, combined = combined.split("\n", 1)
        lines.append(line.rstrip("\r"))
    return combined, lines


def parse_extract_line(line: str) -> dict[str, str]:
    text = line.strip()
    if text.startswith("Dumping /"):
        return {"event": "file", "path": text.split(" ", 1)[1]}
    if text == "Dumping...":
        return {"event": "start", "path": ""}
    if text == "Done!":
        return {"event": "done", "path": ""}
    if text.startswith("Titles:"):
        return {"event": "titles", "path": text.split(":", 1)[1].strip()}
    if text.startswith("Error:") or text.startswith("error:"):
        return {"event": "error", "path": text}
    if not text:
        return {"event": "blank", "path": ""}
    return {"event": "log", "path": text}
