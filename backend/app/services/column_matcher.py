"""Fuzzy column-name matching across two spreadsheets.

Two files often hold the *same* field under cosmetically different headers:

    File 1                File 2
    ------                ------
    VENDOR CODE           Vendor Code
    GSTIN NUMBER          Gst In Number
    PAN NUMBER            Pan Number
    MSME                  MSME(Yes/No)
    MSME STart date       MSME Start Date(DD/MM/YYYY)
    Pan Number*           Pan Number

Exact-name matching lines up none of these, so the user can't pick a key and
nothing compares. This module normalizes headers (case, whitespace,
punctuation, ``*`` required-markers, ``(…)`` qualifiers, pandas ``.1`` dedupe
suffixes) and then pairs them — first by exact normalized equality, then by a
fuzzy similarity fallback — so equivalent columns are treated as the same
logical column.

Pure stdlib (``difflib``) — no extra dependencies.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

# Qualifiers in parentheses carry format hints, not identity: "MSME(Yes/No)"
# and "MSME" are the same column.
_PAREN = re.compile(r"\([^)]*\)")
# pandas appends ".1", ".2", … to duplicate header names on read.
_DUP_SUFFIX = re.compile(r"\.\d+$")
# A leading namespace segment some exports add, e.g. "data/Vendor Name",
# "fields/Pan Number". We strip ONE leading "token/" so it matches a plain
# "Vendor Name" in the other file. Only at the very start, token 2+ chars.
_NS_PREFIX = re.compile(r"^[a-z0-9]{2,}/")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize_header(name: object) -> str:
    """Canonical form of a header used only for *matching* (never displayed).

    Lowercased, with a leading namespace prefix (``data/``…), parenthetical
    qualifiers, ``*`` markers, the pandas duplicate suffix and all
    non-alphanumeric characters removed. So ``"GSTIN NUMBER"`` and
    ``"Gst In Number"`` both become ``"gstinnumber"``, and ``"data/Vendor Name"``
    and ``"Vendor Name*"`` both become ``"vendorname"``.
    """
    s = str(name).strip()
    s = _DUP_SUFFIX.sub("", s)          # drop pandas ".1" dedupe suffix
    s = _PAREN.sub(" ", s)              # drop "(Yes/No)", "(DD/MM/YYYY)", …
    s = s.replace("*", " ")             # drop required-field markers
    s = s.lower()
    s = _NS_PREFIX.sub("", s)           # drop leading "data/" style namespace
    s = _NON_ALNUM.sub("", s)           # collapse spaces/punctuation
    return s


def _is_matchable(norm: str) -> bool:
    # Blank or pandas-placeholder ("Unnamed: 7") headers hold no identity, so
    # they must never be matched to each other.
    return bool(norm) and not norm.startswith("unnamed")


@dataclass
class ColumnMatch:
    """Result of aligning two header lists.

    ``pairs`` are ``(col1, col2, score)`` where ``col1``/``col2`` are the
    *original* header texts in each file and ``score`` is 1.0 for an exact
    normalized match or the fuzzy ratio (0–1) otherwise. ``only_in_1`` /
    ``only_in_2`` are the headers that found no counterpart.
    """

    pairs: list[tuple[str, str, float]]
    only_in_1: list[str]
    only_in_2: list[str]


def match_columns(
    cols1: list[str],
    cols2: list[str],
    *,
    threshold: float = 0.82,
    overrides: list[tuple[str, str]] | None = None,
) -> ColumnMatch:
    """Pair equivalent columns between two files.

    One-to-one: each File 2 column is claimed by at most one File 1 column.
    ``overrides`` (``(file1_col, file2_col)`` pairs) are applied first and are
    authoritative — the user has declared those two columns the same logical
    field, so they are paired no matter how their names compare, and both are
    removed from the automatic pool. Then exact normalized matches are resolved
    (greedy, in File 1 order), then a fuzzy pass pairs remaining columns whose
    similarity meets ``threshold``.

    An override is ignored if either side is not a real column of its file, or
    if either side was already consumed by an earlier override (one column can
    belong to only one pair).
    """
    norm1 = {c: normalize_header(c) for c in cols1}
    norm2 = {c: normalize_header(c) for c in cols2}
    set1, set2 = set(cols1), set(cols2)

    used2: set[str] = set()
    forced1: set[str] = set()
    pairs: list[tuple[str, str, float]] = []
    remaining1: list[str] = []

    # Pass 0 — manual overrides win over everything.
    for c1, c2 in overrides or []:
        if c1 not in set1 or c2 not in set2:
            continue
        if c1 in forced1 or c2 in used2:
            continue
        forced1.add(c1)
        used2.add(c2)
        pairs.append((c1, c2, 1.0))

    # Pass 1 — exact normalized equality.
    for c1 in cols1:
        if c1 in forced1:
            continue
        n1 = norm1[c1]
        if not _is_matchable(n1):
            continue
        hit = next(
            (c2 for c2 in cols2 if c2 not in used2 and norm2[c2] == n1), None
        )
        if hit is not None:
            used2.add(hit)
            pairs.append((c1, hit, 1.0))
        else:
            remaining1.append(c1)

    # Pass 2 — fuzzy best-match for whatever is left.
    for c1 in remaining1:
        n1 = norm1[c1]
        best: str | None = None
        best_score = 0.0
        for c2 in cols2:
            if c2 in used2:
                continue
            n2 = norm2[c2]
            if not _is_matchable(n2):
                continue
            score = SequenceMatcher(None, n1, n2).ratio()
            if score > best_score:
                best_score, best = score, c2
        if best is not None and best_score >= threshold:
            used2.add(best)
            pairs.append((c1, best, round(best_score, 3)))

    matched1 = {p[0] for p in pairs}
    only_in_1 = [c for c in cols1 if c not in matched1]
    only_in_2 = [c for c in cols2 if c not in used2]

    # Keep pairs in File 1's column order for a stable, readable UI.
    order = {c: i for i, c in enumerate(cols1)}
    pairs.sort(key=lambda p: order.get(p[0], 1_000_000))
    return ColumnMatch(pairs=pairs, only_in_1=only_in_1, only_in_2=only_in_2)


def rename_map(match: ColumnMatch) -> dict[str, str]:
    """``{file2_header: file1_header}`` for pairs whose names actually differ.

    Applying this to File 2 (``df2.rename(columns=...)``) makes the matched
    columns share File 1's spelling, so the rest of the engine — key building,
    shared-column detection, cell comparison — works unchanged.

    A rename whose target name already exists in File 2 is skipped, so we never
    manufacture a duplicate column label.
    """
    taken = {c2 for _, c2, _ in match.pairs}
    out: dict[str, str] = {}
    for c1, c2, _ in match.pairs:
        if c1 == c2:
            continue
        if c1 in taken and c1 != c2:   # target spelling already in use
            continue
        out[c2] = c1
    return out
