import importlib.util
import subprocess
from pathlib import Path

import pytest
import yaml


spec = importlib.util.spec_from_file_location("dp9sync", Path(__file__).resolve().parents[1] / "tools/dp9sync.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


@pytest.mark.parametrize("status", ["moved", "orphaned"])
@pytest.mark.parametrize("only", [None, {"example"}])
def test_verify_preserves_curator_status_while_refreshing_data(monkeypatch, status, only):
    text = f"- name: example\n  category: fork-wing\n  status: {status}\n  repo: https://github.com/a/example\n  stars: 1\n  last_push: '2020-01-01'\n"
    records = yaml.safe_load(text)
    monkeypatch.setattr(sync, "repo_data", lambda slug: {"full_name": "a/example", "archived": False, "pushed_at": "2026-01-01T00:00:00Z", "stargazers_count": 2})
    result = yaml.safe_load(sync.pass_verify(records, text, [], False, False, only))[0]
    assert result["status"] == status
    assert result["stars"] == 2


def test_commit_excludes_unrelated_staged_changes(tmp_path, monkeypatch):
    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True, text=True).stdout

    git("init", "-q")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    for name in ("catalog.yaml", "README.md", "docs/index.html", "tools/build.py", "unrelated.txt"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("original\n")
    git("add", ".")
    git("commit", "-qm", "initial")
    (tmp_path / "catalog.yaml").write_text("changed\n")
    (tmp_path / "unrelated.txt").write_text("staged\n")
    git("add", "unrelated.txt")
    monkeypatch.setattr(sync, "ROOT", tmp_path)
    sync.commit_all("sync")
    assert git("diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").splitlines() == ["catalog.yaml"]
    assert git("diff", "--cached", "--name-only").splitlines() == ["unrelated.txt"]


def test_invalid_yaml_rolls_back_all_written_files(tmp_path, monkeypatch):
    catalog = tmp_path / "catalog.yaml"
    readme = tmp_path / "README.md"
    build = tmp_path / "build.py"
    original = {catalog: "- {}\n" * 268, readme: "original readme\n", build: "original build\n"}
    for path, contents in original.items():
        path.write_text(contents)
    monkeypatch.setattr(sync, "CAT_PATH", catalog)
    monkeypatch.setattr(sync, "README_PATH", readme)
    monkeypatch.setattr(sync, "BUILD", build)
    monkeypatch.setattr(sync.sys, "argv", ["dp9sync", "--no-commit"])
    monkeypatch.setattr(sync, "pass_census", lambda *args: ("- [invalid\n", "changed readme\n", "changed build\n"))
    monkeypatch.setattr(sync, "pass_copy_receipts", lambda records, text, report, dry: text)
    with pytest.raises(SystemExit):
        sync.main()
    assert {path: path.read_text() for path in original} == original


def test_census_matches_surviving_vanished_fork_and_adds_distinct_new_copy(monkeypatch):
    records = [
        {"name": "old", "category": "fork-wing", "status": "vanished", "held_fork": "data-path-9/Hookshot-bak"},
        {"name": "gone", "category": "fork-wing", "status": "vanished", "held_fork": "data-path-9/gone"},
    ]
    monkeypatch.setattr(sync, "fork_census", lambda: {"Hookshot-bak": "data-path-9/Hookshot-bak", "Hookshot": "data-path-9/Hookshot"})
    calls = []
    def repo_data(slug):
        calls.append(slug)
        if slug == "data-path-9/Hookshot":
            return {"parent": {"full_name": "new/Hookshot"}}
        if slug == "new/Hookshot":
            return {"full_name": slug, "pushed_at": "2026-01-01T00:00:00Z", "archived": False}
        pytest.fail(f"already cataloged fork was probed as new: {slug}")
    monkeypatch.setattr(sync, "repo_data", repo_data)
    report = []
    text, _, _ = sync.pass_census(records, "existing\n", "readme", "assert len(CATALOG) == 2", report, False, False)
    assert "held_fork: data-path-9/Hookshot\n" in text
    assert calls == ["data-path-9/Hookshot", "new/Hookshot"]
    assert not any("no longer in the account" in line for line in report)
