"""Three-way merge of decoded `.ftu` layouts.

    base    the layout both sides started from   (original 2603 `main.ftu`)
    ours    the community "User Configurated" edit (what we want to keep)
    theirs  the vendor's newer layout              (OTA-latest `main.ftu`)

`merge3` walks the JSON trees: a value only one side changed takes that side's change, a value
both changed identically is kept, and a value both changed differently is a *conflict* that is
reported (and resolved by `prefer`). Lists are merged element-wise when their lengths agree; a
list one side reshaped and the other left alone takes the reshaped one.
"""
from __future__ import annotations

from dataclasses import dataclass, field

_MISSING = object()


@dataclass
class Conflict:
    path: str
    base: object
    ours: object
    theirs: object
    took: str


@dataclass
class MergeResult:
    value: object
    conflicts: list[Conflict] = field(default_factory=list)


def merge3(base, ours, theirs, prefer: str = "ours") -> MergeResult:
    """`prefer` = 'ours' | 'theirs': which side wins a genuine conflict."""
    conflicts: list[Conflict] = []

    def take(o, t, b, path):
        conflicts.append(Conflict(path, None if b is _MISSING else b, None if o is _MISSING else o,
                                  None if t is _MISSING else t, prefer))
        return o if prefer == "ours" else t

    def rec(b, o, t, path):
        if o == t:
            return o
        if o == b:
            return t
        if t == b:
            return o
        if isinstance(b, dict) and isinstance(o, dict) and isinstance(t, dict):
            out = {}
            for k in list(dict.fromkeys([*t, *o, *b])):          # theirs' order first (keeps the vendor layout stable)
                bv, ov, tv = b.get(k, _MISSING), o.get(k, _MISSING), t.get(k, _MISSING)
                v = rec(bv, ov, tv, f"{path}/{k}")
                if v is not _MISSING:
                    out[k] = v
            return out
        if isinstance(b, list) and isinstance(o, list) and isinstance(t, list) and len(b) == len(o) == len(t):
            return [rec(bv, ov, tv, f"{path}[{i}]") for i, (bv, ov, tv) in enumerate(zip(b, o, t))]
        return take(o, t, b, path)

    return MergeResult(rec(base, ours, theirs, ""), conflicts)
