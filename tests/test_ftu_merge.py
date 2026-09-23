"""mods/ftu_merge.merge3: the rules the community-UI merge relies on."""
from mods.ftu_merge import merge3


def test_one_sided_changes_are_taken():
    base = {"a": 1, "b": {"x": 1, "y": 2}, "c": [1, 2]}
    ours = {"a": 9, "b": {"x": 1, "y": 2}, "c": [1, 2]}            # we change a
    theirs = {"a": 1, "b": {"x": 1, "y": 7}, "c": [1, 2, 3]}       # they change b.y and c
    r = merge3(base, ours, theirs)
    assert r.value == {"a": 9, "b": {"x": 1, "y": 7}, "c": [1, 2, 3]}
    assert r.conflicts == []


def test_same_change_on_both_sides_is_not_a_conflict():
    r = merge3({"k": 1}, {"k": 2}, {"k": 2})
    assert r.value == {"k": 2} and r.conflicts == []


def test_true_conflict_is_reported_and_prefer_decides():
    base, ours, theirs = {"t": "old"}, {"t": "mine"}, {"t": "theirs"}
    r = merge3(base, ours, theirs, prefer="ours")
    assert r.value == {"t": "mine"} and [c.path for c in r.conflicts] == ["/t"]
    assert merge3(base, ours, theirs, prefer="theirs").value == {"t": "theirs"}


def test_added_and_removed_keys():
    base = {"keep": 1, "drop": 2}
    ours = {"keep": 1, "add_ours": 3}                               # we drop `drop`, add a key
    theirs = {"keep": 1, "drop": 2, "add_theirs": 4}                # they add a key
    r = merge3(base, ours, theirs)
    assert r.value == {"keep": 1, "add_theirs": 4, "add_ours": 3} and r.conflicts == []


def test_lists_merge_elementwise_when_lengths_agree_else_conflict():
    r = merge3([1, 2, 3], [1, 9, 3], [1, 2, 8])
    assert r.value == [1, 9, 8] and r.conflicts == []
    r = merge3([1, 2], [1], [2, 2])                                 # we shortened, they edited
    assert r.value == [1] and len(r.conflicts) == 1
