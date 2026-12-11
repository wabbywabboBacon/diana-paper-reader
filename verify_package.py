"""Verify this distribution's relative paths, file sizes and SHA-256 manifest."""
import hashlib
import json
from pathlib import Path
import re
import sys

IGNORED_DIRS = {".git", "node_modules", "__pycache__", ".pytest_cache"}
IGNORED_FILES = {".DS_Store", "Thumbs.db"}


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key in manifest: {key}")
        result[key] = value
    return result


def ignored(path):
    return (any(part in IGNORED_DIRS or part.startswith(".venv") for part in path.parts)
            or path.name in IGNORED_FILES or path.suffix in {".pyc", ".pyo"})


def reject_links(path):
    """Reject symbolic links and Windows directory junctions before traversal."""
    for part in [*reversed(path.parents), path]:
        if part.is_symlink() or (hasattr(part, "is_junction") and part.is_junction()):
            raise ValueError(f"Symbolic link or junction is not permitted: {part}")


def files_under(root):
    reject_links(root)
    pending = [root]
    while pending:
        for path in sorted(pending.pop().iterdir()):
            if ignored(path.relative_to(root)):
                continue
            reject_links(path)
            if path.is_dir():
                pending.append(path)
            elif path.is_file():
                yield path
            else:
                raise ValueError(f"Unsupported filesystem entry: {path}")


def file_inventory(root):
    return {p.relative_to(root).as_posix(): sha256_file(p)
            for p in files_under(root)}


def verify_package(root):
    root = Path(root).absolute()
    reject_links(root)
    root = root.resolve()
    manifest_path = root / "manifest.json"
    reject_links(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs)
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be an object")
    entries = manifest.get("files")
    if not isinstance(entries, list) or not entries:
        raise ValueError("Manifest must contain a nonempty files array")
    expected, folded, errors = {}, set(), []
    for item in entries:
        if not isinstance(item, dict):
            raise ValueError("Manifest file record must be an object")
        name = item.get("path")
        if (not isinstance(name, str) or not name or "\\" in name or ":" in name
                or any(part in {"", ".", ".."} for part in name.split("/"))
                or name == "manifest.json" or ignored(Path(name))):
            raise ValueError(f"Unsafe or excluded manifest path: {name!r}")
        if name.casefold() in folded:
            raise ValueError(f"Duplicate manifest path: {name}")
        folded.add(name.casefold())
        size, sha = item.get("bytes"), item.get("sha256")
        if (not isinstance(size, int) or isinstance(size, bool) or size < 0
                or not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha)):
            raise ValueError(f"Invalid size or SHA-256: {name}")
        path = root / name
        reject_links(path)
        if not path.resolve().is_relative_to(root):
            raise ValueError(f"Path escapes package: {name}")
        expected[name] = sha
        if not path.is_file():
            errors.append(f"Missing file: {name}")
        elif path.stat().st_size != size or sha256_file(path) != sha:
            errors.append(f"File mismatch: {name}")
    actual = {p.relative_to(root).as_posix() for p in files_under(root) if p != manifest_path}
    errors.extend(f"Unlisted file: {name}" for name in sorted(actual - expected.keys()))
    if errors:
        raise ValueError("Package integrity check failed:\n" + "\n".join(errors))
    return manifest


def main():
    try:
        manifest = verify_package(Path(__file__).resolve().parent)
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"PASS: {len(manifest['files'])} matched files; release {manifest.get('release', 'unspecified')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
