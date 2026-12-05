from shouldercheck.records.redirects import load_redirects
from shouldercheck.records.scan import scan_tree
from tests.records.conftest import check, load, rows


def moves(root):
    cfg = load(root)
    return load_redirects(cfg, scan_tree(cfg))


def test_a_chain_resolves_to_its_last_existing_target(tree):
    root = tree(
        {
            "archive/b/moved.tsv": "notes/a.md\tmid/a.md\n",
            "archive/c/moved.tsv": "mid/a.md\tarchive/c/a.md\n",
            "archive/c/a.md": "x",
        }
    )
    assert moves(root).resolve("notes/a.md") == "archive/c/a.md"
    assert moves(root).resolve("notes/other.md") is None
    assert rows(check(root), "redirect") == []


def test_a_folder_prefix_moves_every_path_under_it(tree):
    root = tree(
        {
            "archive/proj/moved.tsv": "# moved after review\n\nwork/proj/\tarchive/proj/\n",
            "archive/proj/log/2026-01.md": "x",
        }
    )
    found = moves(root)
    assert found.resolve("work/proj/log/2026-01.md") == "archive/proj/log/2026-01.md"
    assert found.resolve("work/proj") == "archive/proj"
    assert found.resolve("work/project/log/2026-01.md") is None
    assert found.resolve("work/proj/log/gone.md") is None


def test_a_cycle_is_refused_and_reported(tree):
    root = tree({"t/moved.tsv": "a.md\tb.md\nb.md\ta.md\n"})
    assert moves(root).resolve("a.md") is None
    assert [(s, p, line, t) for s, p, line, t in rows(check(root), "redirect")] == [
        ("error", "t/moved.tsv", 1, "a.md"),
        ("error", "t/moved.tsv", 2, "b.md"),
    ]
    messages = [f.message for f in check(root).findings if f.check == "redirect"]
    assert messages == ["cycle: a.md -> b.md -> a.md", "cycle: b.md -> a.md -> b.md"]


def test_a_folder_moved_into_itself_is_a_cycle_not_a_loop(tree):
    root = tree({"a/b/moved.tsv": "a/\ta/b/\n"})
    assert moves(root).resolve("a/x.md") is None
    assert [f.message for f in check(root).findings if f.check == "redirect"] == ["cycle: a/ -> a/"]


def test_a_missing_target_is_refused_and_reported(tree):
    root = tree({"new/moved.tsv": "old/a.md\tnew/a.md\n"})
    assert moves(root).resolve("old/a.md") is None
    found = [f for f in check(root).findings if f.check == "redirect"]
    assert [(f.path, f.line, f.target, f.message) for f in found] == [
        ("new/moved.tsv", 1, "old/a.md", "target not found: new/a.md")
    ]


def test_two_tables_with_different_targets_are_both_refused(tree):
    root = tree(
        {
            "x/moved.tsv": "old.md\tx/old.md\n",
            "y/moved.tsv": "old.md\ty/old.md\nsame.md\ty/same.md\n",
            "z/moved.tsv": "same.md\ty/same.md\n",
            "x/old.md": "x",
            "y/old.md": "x",
            "y/same.md": "x",
        }
    )
    found = moves(root)
    assert found.resolve("old.md") is None
    assert found.resolve("same.md") == "y/same.md"
    assert rows(check(root), "redirect") == [
        ("error", "x/moved.tsv", 1, "old.md"),
        ("error", "y/moved.tsv", 1, "old.md"),
    ]
    messages = {f.message for f in check(root).findings if f.check == "redirect"}
    assert messages == {"conflicting targets: x/old.md, y/old.md"}


def test_malformed_rows_are_reported_and_unused(tree):
    root = tree(
        {
            "t/moved.tsv": "a.md b.md\n/abs.md\tt/a.md\n../up.md\tt/a.md\nd/\tt/a.md\n",
            "t/a.md": "x",
        }
    )
    assert moves(root).resolve("a.md") is None
    assert moves(root).resolve("d") is None
    assert [line for _, _, line, _ in rows(check(root), "redirect")] == [1, 2, 3, 4]


def test_the_redirect_check_can_be_turned_off(tree):
    root = tree({"t/moved.tsv": "a.md\tb.md\n"})
    assert rows(check(root, "[checks]\nredirect = 'off'\n"), "redirect") == []
