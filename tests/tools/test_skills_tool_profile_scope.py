"""Regression tests for profile-scoped skill reads.

These tests cover the gateway/profile-routing bug where tools.skills_tool was
imported under one HERMES_HOME and later used inside another profile scope.
Read-only skill operations must honor the current context-local HERMES_HOME.
"""

from __future__ import annotations

import importlib
import json
import tempfile
from pathlib import Path

from hermes_constants import reset_hermes_home_override, set_hermes_home_override


def _write_skill(skills_root: Path, rel_dir: str, name: str, marker: str) -> None:
    skill_dir = skills_root / rel_dir
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {marker}\n---\n\n# {name}\n\n{marker}\n",
        encoding="utf-8",
    )


def _clear_external_dir_cache() -> None:
    try:
        from agent.skill_utils import _external_dirs_cache_clear

        _external_dirs_cache_clear()
    except Exception:
        pass


def test_skill_view_uses_current_profile_scope_after_default_import():
    with tempfile.TemporaryDirectory() as tmp:
        root_home = Path(tmp) / "hermes"
        research_home = root_home / "profiles" / "research"
        external_dir = root_home / "external-skills"

        _write_skill(
            root_home / "skills",
            "media/youtube-content",
            "youtube-content",
            "DEFAULT_YOUTUBE_SKILL",
        )
        _write_skill(
            root_home / "skills",
            "default-only-skill",
            "default-only-skill",
            "DEFAULT_ONLY_SKILL",
        )
        _write_skill(
            research_home / "skills",
            "media/youtube-content",
            "youtube-content",
            "RESEARCH_YOUTUBE_SKILL",
        )
        _write_skill(
            research_home / "skills",
            "research-only-skill",
            "research-only-skill",
            "RESEARCH_ONLY_SKILL",
        )
        _write_skill(
            external_dir,
            "external-research-skill",
            "external-research-skill",
            "EXTERNAL_RESEARCH_SKILL",
        )

        root_home.mkdir(parents=True, exist_ok=True)
        research_home.mkdir(parents=True, exist_ok=True)
        (root_home / "config.yaml").write_text(
            "skills:\n  external_dirs: []\n",
            encoding="utf-8",
        )
        (research_home / "config.yaml").write_text(
            f"skills:\n  external_dirs:\n    - {external_dir.as_posix()}\n",
            encoding="utf-8",
        )

        default_token = set_hermes_home_override(root_home)
        try:
            import tools.skills_tool as skills_tool

            skills_tool = importlib.reload(skills_tool)
            _clear_external_dir_cache()

            research_token = set_hermes_home_override(research_home)
            try:
                _clear_external_dir_cache()
                viewed = json.loads(skills_tool.skill_view("youtube-content"))
                assert viewed["success"] is True
                assert "RESEARCH_YOUTUBE_SKILL" in viewed["content"]
                assert "DEFAULT_YOUTUBE_SKILL" not in viewed["content"]
                assert Path(viewed["skill_dir"]) == research_home / "skills" / "media" / "youtube-content"

                listed = json.loads(skills_tool.skills_list())
                names = {item["name"] for item in listed["skills"]}
                assert "youtube-content" in names
                assert "research-only-skill" in names
                assert "external-research-skill" in names
                assert "default-only-skill" not in names
            finally:
                reset_hermes_home_override(research_token)

            _clear_external_dir_cache()
            viewed_default = json.loads(skills_tool.skill_view("youtube-content"))
            assert viewed_default["success"] is True
            assert "DEFAULT_YOUTUBE_SKILL" in viewed_default["content"]
            assert "RESEARCH_YOUTUBE_SKILL" not in viewed_default["content"]
            assert Path(viewed_default["skill_dir"]) == root_home / "skills" / "media" / "youtube-content"
        finally:
            reset_hermes_home_override(default_token)
            _clear_external_dir_cache()
