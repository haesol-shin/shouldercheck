from shouldercheck.cli import main
from tests.records.conftest import check, rows

NOTES = "# Notes\n\n## NOW\n\nnow\n\n## NEXT\n\nnext\n"


def resume(*selectors: str) -> str:
    listed = ", ".join(f'"{s}"' for s in selectors)
    return f"[resume]\nselectors = [{listed}]\n"


def lines(*selectors: str) -> str:
    listed = ", ".join(f'"{s}"' for s in selectors)
    return f"[size]\nline_chars = 100\nline_sections = [{listed}]\n"


def found(root, config):
    return [(s, p, t) for s, p, _, t in rows(check(root, config), "selectors")]


def messages(root, config):
    return [f.message for f in check(root, config).findings if f.check == "selectors"]


def test_valid_selectors_give_no_finding(tree):
    root = tree({"p/a.md": NOTES, "p/b.md": "# B\n"})
    config = resume("p/a.md#NOW", "./p/a.md", "p/b.md") + lines("p/*.md#NEXT")
    assert found(root, config) == []


def test_a_resume_selector_whose_file_is_missing_is_an_error_on_that_path(tree):
    root = tree({"a.md": NOTES})
    assert found(root, resume("gone.md#NOW")) == [("error", "gone.md", "gone.md#NOW")]
    assert messages(root, resume("gone.md#NOW")) == ["[resume] selectors: no such file"]


def test_a_resume_selector_outside_the_root_is_reported(tree):
    root = tree({"base/a.md": NOTES, "outside.md": NOTES})
    report = check(root / "base", resume("../outside.md"))
    assert [f.message for f in report.findings] == [
        "[resume] selectors: path leaves the record base"
    ]


def test_a_resume_selector_whose_heading_matches_no_section_is_reported(tree):
    root = tree({"a.md": NOTES})
    assert found(root, resume("a.md#LATER")) == [("error", "a.md", "a.md#LATER")]
    assert messages(root, resume("a.md#LATER")) == ["[resume] selectors: no heading matches"]


def test_a_resume_selector_matching_two_sections_names_their_lines(tree):
    root = tree({"a.md": NOTES + "\n## NOW\n\nagain\n"})
    assert found(root, resume("a.md#NOW")) == [("error", "a.md", "a.md#NOW")]
    assert messages(root, resume("a.md#NOW")) == [
        "[resume] selectors: 2 headings match (lines 3, 11)"
    ]


def test_a_line_sections_glob_that_matches_no_file_is_reported(tree):
    root = tree({"p/a.md": NOTES, "skip/a.md": NOTES})
    config = lines("q/*.md#NOW", "skip/*.md#NOW") + 'exclude = ["skip/**"]\n'
    assert found(root, config) == [
        ("error", "q/*.md", "q/*.md#NOW"),
        ("error", "skip/*.md", "skip/*.md#NOW"),
    ]
    assert messages(root, config)[0] == "[size] line_sections: no file in scope matches the glob"


def test_a_glob_is_reported_only_when_no_matched_file_has_the_section(tree):
    root = tree({"p/a.md": NOTES, "p/b.md": "# B\n", "q/c.md": "# C\n\nNOW\n"})
    config = lines("p/*.md#NOW", "q/*.md#NOW")
    assert found(root, config) == [("error", "q/*.md", "q/*.md#NOW")]
    assert messages(root, config) == [
        "[size] line_sections: no heading matches in 1 matching file(s)"
    ]


def test_severity_follows_checks_and_the_check_can_be_off(tree):
    root = tree({"a.md": NOTES})
    config = resume("a.md#LATER")
    assert found(root, config + '[checks]\nselectors = "warn"\n') == [
        ("warn", "a.md", "a.md#LATER")
    ]
    assert found(root, config + '[checks]\nselectors = "off"\n') == []


def test_a_malformed_resume_table_is_reported_on_the_profile(tree):
    root = tree({"a.md": NOTES})
    assert found(root, '[resume]\nselectors = "a.md"\n') == [("error", "shck.toml", "[resume]")]


def test_an_edit_that_breaks_a_selector_fails_a_paths_run(tree, capsys):
    root = tree({"a.md": "# Notes\n", "b.md": NOTES})
    (root / "shck.toml").write_text(resume("a.md#NOW", "b.md#NOW"), encoding="utf-8")
    argv = ["check", "--root", str(root), "--fail-on", "error", "--paths"]
    assert main([*argv, "a.md"]) == 1
    out = capsys.readouterr().out
    assert "a.md#NOW" in out and "b.md#NOW" not in out
    assert main([*argv, "b.md"]) == 0
