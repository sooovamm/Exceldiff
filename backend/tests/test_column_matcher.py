"""Tests for cross-file column-name matching."""

from app.services.column_matcher import match_columns, normalize_header, rename_map


def test_normalize_collapses_case_space_punctuation_markers():
    assert normalize_header("VENDOR CODE") == "vendorcode"
    assert normalize_header("Vendor Code") == "vendorcode"
    assert normalize_header("GSTIN NUMBER") == normalize_header("Gst In Number")
    assert normalize_header("Pan Number*") == normalize_header("Pan Number")
    assert normalize_header("MSME(Yes/No)") == normalize_header("MSME")
    assert normalize_header("Vendor Name .1") == normalize_header("Vendor Name")


def test_leading_namespace_prefix_is_stripped():
    # Flattened-JSON exports prefix every column with "data/".
    assert normalize_header("data/Vendor Name") == normalize_header("Vendor Name*")
    assert normalize_header("data/PAN Number") == normalize_header("Pan Number*")
    assert normalize_header("data/e-mail") == normalize_header("Email")
    # Only the leading segment is stripped; internal slashes still collapse.
    assert normalize_header("data/GST Reg Type") == normalize_header("GST Reg Type")


def test_namespace_prefixed_csv_matches_plain_xlsx():
    cols1 = ["data/Vendor Code", "data/PAN Number", "data/Bank Name"]
    cols2 = ["Vendor Code*", "Pan Number*", "Bank Name"]
    match = match_columns(cols1, cols2)
    assert len(match.pairs) == 3
    assert match.only_in_1 == []


def test_exact_normalized_pairs_the_users_columns():
    cols1 = ["VENDOR CODE", "GSTIN NUMBER", "BANK NAME", "PAN NUMBER", "MSME"]
    cols2 = ["Vendor Code", "Gst In Number", "Bank Name", "Pan Number",
             "MSME(Yes/No)"]
    match = match_columns(cols1, cols2)
    mapped = {c1: c2 for c1, c2, _ in match.pairs}
    assert mapped["VENDOR CODE"] == "Vendor Code"
    assert mapped["GSTIN NUMBER"] == "Gst In Number"
    assert mapped["PAN NUMBER"] == "Pan Number"
    assert mapped["MSME"] == "MSME(Yes/No)"
    assert match.only_in_1 == []
    assert match.only_in_2 == []


def test_fuzzy_matches_near_names_above_threshold():
    cols1 = ["MSME Start Date"]
    cols2 = ["MSME Start Date(DD/MM/YYYY)"]
    match = match_columns(cols1, cols2)
    assert len(match.pairs) == 1
    assert match.pairs[0][2] >= 0.82


def test_unnamed_and_blank_headers_never_match_each_other():
    match = match_columns(["Unnamed: 27", ""], ["Unnamed: 27", ""])
    assert match.pairs == []
    assert set(match.only_in_1) == {"Unnamed: 27", ""}


def test_one_to_one_pairing():
    # Two File 1 columns normalize the same; only one File 2 column exists.
    match = match_columns(["Email", "E-mail"], ["email"])
    assert len(match.pairs) == 1
    assert match.pairs[0][1] == "email"


def test_rename_map_targets_file1_spelling_and_skips_collisions():
    match = match_columns(["Vendor Code"], ["VENDOR CODE"])
    assert rename_map(match) == {"VENDOR CODE": "Vendor Code"}


def test_override_pairs_columns_the_fuzzy_pass_would_miss():
    # "gstinnumber" vs "gstin" are only ~0.63 similar — below threshold — so
    # without an override they stay unmatched.
    cols1 = ["GST IN Number*"]
    cols2 = ["data/GSTIN"]
    assert match_columns(cols1, cols2).pairs == []

    match = match_columns(
        cols1, cols2, overrides=[("GST IN Number*", "data/GSTIN")]
    )
    assert match.pairs == [("GST IN Number*", "data/GSTIN", 1.0)]
    assert match.only_in_1 == []
    assert match.only_in_2 == []
    assert rename_map(match) == {"data/GSTIN": "GST IN Number*"}


def test_override_wins_over_an_automatic_match():
    # File 2 has both an (empty) namesake and the real column; the override
    # steals File 1's column from the exact-name auto-match.
    cols1 = ["GST IN Number*"]
    cols2 = ["GST IN Number*", "data/GSTIN"]
    auto = match_columns(cols1, cols2)
    assert auto.pairs[0][1] == "GST IN Number*"  # exact-name auto-match

    match = match_columns(
        cols1, cols2, overrides=[("GST IN Number*", "data/GSTIN")]
    )
    assert match.pairs == [("GST IN Number*", "data/GSTIN", 1.0)]
    # The empty namesake is now unmatched.
    assert match.only_in_2 == ["GST IN Number*"]


def test_invalid_or_duplicate_overrides_are_ignored():
    cols1 = ["A", "B"]
    cols2 = ["X", "Y"]
    match = match_columns(
        cols1,
        cols2,
        overrides=[
            ("A", "X"),        # valid
            ("A", "Y"),        # A already consumed -> ignored
            ("B", "X"),        # X already consumed -> ignored
            ("nope", "Y"),     # col1 not a real column -> ignored
            ("B", "zzz"),      # col2 not a real column -> ignored
        ],
    )
    assert ("A", "X", 1.0) in match.pairs
    assert match.only_in_1 == ["B"]
    assert match.only_in_2 == ["Y"]
