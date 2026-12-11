"""Install the verified seven Diana skills, shared rules and companion pipeline."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import tempfile

from verify_package import file_inventory, ignored, reject_links, verify_package, sha256_file

ROOT = Path(__file__).resolve().parent
SKILLS = (
    "diana-source-map", "diana-local-claim-forest-compact", "diana-local-meaning",
    "diana-paper-ground", "diana-semantic-groups", "diana-paper-links", "diana-reading-transfer",
)

SHARED_FILES = ("CORE_RULES.md", "SYMBOLS.md", "CHANGELOG.md")

def component_inventory(path):
    reject_links(path)
    return {"@file": sha256_file(path)} if path.is_file() else file_inventory(path)

def pipeline_identity(path):
    reject_links(path / "release.json")
    try:
        return json.loads((path / "release.json").read_text(encoding="utf-8")).get("format") == "diana.pipeline.release"
    except (OSError, ValueError, AttributeError):
        return False


def install(root, dest, *, replace=False, dry_run=False):
    manifest = verify_package(root)
    root = Path(root).resolve()
    dest = Path(dest).expanduser().absolute()
    reject_links(dest)
    dest = dest.resolve()
    host = dest.parent
    if dest.name in {"pipeline", "diana-skill-backups", *SHARED_FILES}:
        raise ValueError("Choose a skills directory separate from pipeline and diana-skill-backups")
    if dest.exists() and not dest.is_dir():
        raise ValueError(f"Skills destination is not a directory: {dest}")
    sources = [(root / "current/skills" / name, dest / name) for name in SKILLS]
    sources.append((root / "current/pipeline", host / "pipeline"))
    if not pipeline_identity(root / "current/pipeline"):
        raise ValueError("Package is missing its Diana companion pipeline release")
    sources.extend((root / "current" / name, host / name) for name in SHARED_FILES)
    plans = []

    def checked_target(target):
        reject_links(target)
        allowed_parent = host if target.name in {"pipeline", *SHARED_FILES} else dest
        if target.resolve().parent != allowed_parent:
            raise ValueError(f"Unexpected installation target: {target}")
        if target.is_relative_to(root) or root.is_relative_to(target):
            raise ValueError(f"Installation target overlaps this package: {target}")

    for source, target in sources:
        checked_target(target)
        is_file = source.name in SHARED_FILES
        if (not source.is_file() if is_file else not source.is_dir()) or (source.name in SKILLS and not (source / "SKILL.md").is_file()):
            raise ValueError(f"Missing package component: {source}")
        relative = source.relative_to(root).as_posix()
        if is_file:
            expected = {"@file": row["sha256"] for row in manifest["files"] if row["path"] == relative}
        else:
            prefix = relative + "/"
            expected = {row["path"][len(prefix):]: row["sha256"] for row in manifest["files"] if row["path"].startswith(prefix)}
        if not expected:
            raise ValueError(f"Component is absent from manifest: {source}")
        if target.exists() and (not target.is_file() if is_file else not target.is_dir()):
            raise ValueError(f"Installation target has the wrong file/directory type: {target}")
        if target.exists() and target.name == "pipeline" and not pipeline_identity(target):
            raise ValueError(f"Refusing to replace an unrelated pipeline directory: {target}")
        previous = component_inventory(target) if target.exists() else None
        same = previous == expected
        if previous is not None and not same and not replace:
            raise ValueError(f"{target} already differs; use --replace to back it up and update")
        plans.append((source, target, expected, previous, same))
    for _, target, _, _, same in plans:
        print(("Unchanged: " if same else "Install: ") + str(target))
    print("Pipeline CLI: " + str(host / "pipeline/diana.py"))
    changes = [plan for plan in plans if not plan[-1]]
    if dry_run:
        print("Dry run: no files written.")
        return None
    if not changes:
        print("All seven skills, shared rules and the companion pipeline already match.")
        return None

    host.mkdir(parents=True, exist_ok=True)
    reject_links(host)
    staging = Path(tempfile.mkdtemp(prefix="diana-install-", dir=host)).resolve()
    backup = host / "diana-skill-backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    installed, moved = [], []

    def remove_staging():
        reject_links(staging)
        if staging.parent != host or not staging.name.startswith("diana-install-"):
            raise ValueError(f"Unexpected staging directory: {staging}")
        shutil.rmtree(staging)

    try:
        # Verify every staged copy before changing any old component.
        for source, target, expected, _, _ in changes:
            staged = staging / target.name
            if source.is_file():
                shutil.copy2(source, staged)
            else:
                shutil.copytree(source, staged, ignore=lambda folder, names: [n for n in names if ignored(Path(n))])
            if component_inventory(staged) != expected:
                raise ValueError(f"Staged component does not match manifest: {source.name}")
        for _, target, _, previous, _ in changes:
            checked_target(target)
            current = component_inventory(target) if target.exists() else None
            if current != previous:
                raise ValueError(f"Installation target changed during preparation: {target}")
        reject_links(backup)
        if backup.resolve().parent != host / "diana-skill-backups":
            raise ValueError(f"Unexpected backup path: {backup}")
        for _, target, expected, previous, _ in changes:
            checked_target(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            if previous is not None:
                backup.mkdir(parents=True, exist_ok=True)
                saved = backup / target.name
                target.rename(saved)
                moved.append((target, saved))
                print("Backup: " + str(saved))
            (staging / target.name).rename(target)
            installed.append((target, expected))
            if component_inventory(target) != expected:
                raise ValueError(f"Installed component mismatch: {target}")
    except Exception:
        # Remove only the exact new components created by this invocation.
        for target, expected in reversed(installed):
            checked_target(target)
            if component_inventory(target) != expected:
                raise ValueError(f"New installation changed externally; preserve it and recover old files from {backup}")
            if target.is_file():
                target.unlink()
            else:
                shutil.rmtree(target)
        for target, saved in reversed(moved):
            checked_target(target)
            reject_links(saved)
            if saved.parent != backup or target.exists():
                raise ValueError(f"Cannot safely restore backup: {saved}")
            saved.rename(target)
        raise
    finally:
        remove_staging()
    print("Installed seven Diana skills, shared rules and the companion pipeline. Skills are available on the next Codex turn.")
    return backup if moved else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path,
                        default=Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "skills")
    parser.add_argument("--replace", action="store_true", help="Back up and replace different existing Diana versions")
    parser.add_argument("--dry-run", action="store_true", help="Verify and print the installation plan without writing files")
    args = parser.parse_args(argv)
    try:
        install(ROOT, args.dest, replace=args.replace, dry_run=args.dry_run)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
