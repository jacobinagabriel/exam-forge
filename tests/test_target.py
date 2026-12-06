import pytest

from examforge.io import DataError
from examforge.target import Target, load_target


def make(content, parts):
    return Target({"id": "t", "title": "T", "sections": [{"title": "S", "parts": parts}], "content": content})


def test_demo_quotas(demo):
    t = load_target("demo")
    q = t.quotas
    assert (q["lang"], q["lang.reading"], q["lang.grammar"]) == (4, 3, 1)
    assert q["lang.grammar.punctuation"] + q["lang.grammar.agreement"] == 1
    assert (q["math"], q["math.arithmetic"], q["math.geometry"]) == (3, 2, 1)
    assert t.total == 7


def test_largest_remainder_sums_to_parent():
    content = [{"id": "a", "title": "A", "children": [{"id": f"a{i}", "title": str(i)} for i in range(3)]}]
    t = make(content, [{"node": "a", "count": 10}])
    assert sorted(t.quotas[f"a{i}"] for i in range(3)) == [3, 3, 4]
    assert sum(t.quotas[f"a{i}"] for i in range(3)) == 10


def test_explicit_counts_cannot_exceed_parent():
    content = [{"id": "a", "title": "A", "children": [{"id": "a1", "title": "1", "count": 5}]}]
    with pytest.raises(DataError):
        make(content, [{"node": "a", "count": 3}])


def test_overlapping_parts_rejected():
    content = [{"id": "a", "title": "A", "children": [{"id": "a1", "title": "1"}]}]
    with pytest.raises(DataError):
        make(content, [{"node": "a", "count": 3}, {"node": "a1", "count": 1}])


def test_duplicate_node_ids_rejected():
    content = [{"id": "a", "title": "A"}, {"id": "a", "title": "B"}]
    with pytest.raises(DataError):
        make(content, [{"node": "a", "count": 1}])
