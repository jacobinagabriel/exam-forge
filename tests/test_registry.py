import pytest

from examforge.io import DataError
from examforge.registry import Registry, fingerprint, normalize_url


def test_normalize_url():
    assert normalize_url("https://www.Example.com/a/b/?x=1#f") == "example.com/a/b"
    assert normalize_url("http://example.com/a/b") == "example.com/a/b"


def test_fingerprint_needs_all_fields():
    assert fingerprint("VUNESP", "Prefeitura de São Carlos", 2011, "Professor I") == \
        "vunesp|prefeitura-de-sao-carlos|2011|professor-i"
    assert fingerprint("VUNESP", None, 2011, "Professor I") is None


def test_dedupe_by_url_and_fingerprint(demo):
    reg = Registry.load()
    meta = dict(board="Demo Board", organization="Demo Town", year=2029, role="Clerk")
    e, created = reg.add(["https://mirror-a.org/quiz.pdf"], seen_by="run1", **meta)
    assert created and e["key"].startswith("fp:")
    e2, created = reg.add(["https://mirror-b.org/other.pdf"], seen_by="run2", **meta)
    assert not created and e2 is e and len(e["urls"]) == 2 and e["seen_by"] == ["run1", "run2"]
    e3, created = reg.add(["http://www.mirror-a.org/quiz.pdf?dl=1"])
    assert not created and e3 is e
    reg.save()
    assert Registry.load().lookup("https://mirror-b.org/other.pdf")["key"] == e["key"]


def test_discard_requires_reason_and_is_never_revived(demo):
    reg = Registry.load()
    e, _ = reg.add(["https://x.org/exam.pdf"])
    with pytest.raises(DataError):
        reg.discard(e["key"], reason="")
    reg.discard(e["key"], reason="image-only PDF")
    again, created = reg.add(["https://x.org/exam.pdf"], status="candidate", seen_by="run9")
    assert not created and again["status"] == "discarded" and again["reason"] == "image-only PDF"
    with pytest.raises(DataError):
        reg.add(["https://y.org/z.pdf"], status="blocked")


def _add_one(path, i):
    with Registry.editing(path) as reg:
        reg.add([f"https://example.org/exam-{i}.pdf"], status="candidate")


def test_parallel_edits_keep_every_entry(tmp_path):
    from concurrent.futures import ProcessPoolExecutor
    path = tmp_path / "registry.json"
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(_add_one, [path] * 12, range(12)))
    assert len(Registry.load(path).entries) == 12
