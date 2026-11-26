"""Static scan of a ZIP of Python files. Reads in memory; never extracts or runs."""
import io
import zipfile
from typing import List, Tuple

from . import config
from .static_checker import Issue, check_python

SKIP_DIRS = {".venv", "venv", "__pycache__", "node_modules", ".git",
             "site-packages", "__MACOSX"}


class ScanError(Exception):
    pass


def scan_zip(data: bytes) -> Tuple[List[Tuple[str, List[Issue]]], List[str]]:
    """Return ([(path, issues)], skipped_paths)."""
    results, skipped, total = [], [], 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for info in sorted(archive.infolist(), key=lambda i: i.filename):
                name = info.filename
                if info.is_dir() or not name.endswith(".py") \
                        or SKIP_DIRS.intersection(name.split("/")):
                    continue
                if len(results) >= config.MAX_PROJECT_FILES \
                        or total + info.file_size > config.MAX_PROJECT_BYTES:
                    skipped.append(name)
                    continue
                total += info.file_size
                try:
                    code = archive.read(info).decode("utf-8-sig")
                except (UnicodeDecodeError, RuntimeError, NotImplementedError,
                        zipfile.BadZipFile, OSError):
                    skipped.append(name)
                    continue
                results.append((name, check_python(code)))
    except (zipfile.BadZipFile, OSError) as exc:
        raise ScanError("This is not a readable ZIP file.") from exc
    return results, skipped


def build_report(results, skipped) -> str:
    issues = [i for _, found in results for i in found]
    lines = ["# Project Scan Report", "",
             f"Files scanned: {len(results)}  ",
             f"Issues found: {len(issues)}  ",
             "By severity: " + ", ".join(
                 f"{s} {sum(i.severity == s for i in issues)}"
                 for s in ("High", "Medium", "Low"))]
    for path, found in results:
        if found:
            lines += ["", f"## `{path.replace('`', '')}`"]
            lines += [f"- Line {i.line} [{i.severity}]: {i.message}" for i in found]
    if skipped:
        lines += ["", f"## Skipped ({len(skipped)})"]
        lines += [f"- `{p.replace('`', '')}`" for p in skipped]
    return "\n".join(lines) + "\n"
