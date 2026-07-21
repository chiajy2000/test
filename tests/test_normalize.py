from lawscraper.normalize import (
    dedup_key,
    normalize_name,
    normalize_phone,
    normalize_state,
    normalize_zip,
)


def test_normalize_name_strips_suffixes_and_punctuation():
    assert normalize_name("Harbor & Vance Injury Law, LLP") == "harbor vance injury"
    assert normalize_name("Cascade Trial Attorneys") == "cascade trial"


def test_normalize_phone_reduces_to_ten_digits():
    assert normalize_phone("(415) 555-0142") == "4155550142"
    assert normalize_phone("1-415-555-0142") == "4155550142"
    assert normalize_phone("tel:+1 (415) 555.0142") == "4155550142"
    assert normalize_phone(None) == ""


def test_normalize_zip():
    assert normalize_zip("94105-1234") == "94105"
    assert normalize_zip("CA 94105") == "94105"
    assert normalize_zip(None) == ""


def test_normalize_state_accepts_names_and_codes():
    assert normalize_state("California") == "ca"
    assert normalize_state("ca") == "ca"
    assert normalize_state("CA") == "ca"
    assert normalize_state("Nowhere") is None


def test_dedup_key_stable_across_formatting():
    a = dedup_key("Harbor & Vance Injury Law, LLP", "(415) 555-0142", "94105-1234")
    b = dedup_key("harbor and vance injury law llp", "1-415-555-0142", "94105")
    assert a == b


def test_dedup_key_differs_for_different_firms():
    a = dedup_key("Harbor & Vance", "4155550142", "94105")
    b = dedup_key("Sunbelt Injury", "5125550199", "78701")
    assert a != b
