"""Guard: internal notes and private files never enter the tracked tree."""

import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_NAMES = {
    "STATE.md",
    "TODO.md",
    "PLAN.md",
    "NOTES.md",
    "SCRATCH.md",
    ".env",
}
FORBIDDEN_SUFFIXES = (".db", ".log", ".pyc", "~", ".swp", ".swo")


def tracked_files() -> list[str]:
    git = shutil.which("git")
    assert git is not None, "git is required to inspect the tracked tree"
    result = subprocess.run(  # noqa: S603 - resolved git path, fixed arguments
        [git, "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def test_no_internal_notes_or_private_files_tracked() -> None:
    offenders = [
        path
        for path in tracked_files()
        if Path(path).name in FORBIDDEN_NAMES or path.endswith(FORBIDDEN_SUFFIXES)
    ]
    assert offenders == []


def test_gitignore_covers_required_patterns() -> None:
    patterns = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for required in (".env", "__pycache__/", ".pytest_cache/", ".venv/", "dist/", "build/"):
        assert required in patterns
