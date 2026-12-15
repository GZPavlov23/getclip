import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "release_notes", Path(__file__).resolve().parent.parent / "scripts" / "release_notes.py",
)
release_notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release_notes)

README = """# App

## Changelog

**v0.4.0**
- New thing.
- Other thing.

**v0.3.0**
- Old thing.

## Built with
"""


def test_takes_only_the_requested_versions_entry():
    assert release_notes.changelog_section(README, "v0.4.0") == "- New thing.\n- Other thing."
    assert release_notes.changelog_section(README, "v0.3.0") == "- Old thing."


def test_missing_version_is_an_error():
    with pytest.raises(ValueError):
        release_notes.changelog_section(README, "v9.9.9")


def test_real_readme_has_an_entry_for_the_current_version():
    readme = (Path(__file__).resolve().parent.parent / "README.md").read_text()
    assert release_notes.changelog_section(readme, f"v{release_notes.app_version()}")
