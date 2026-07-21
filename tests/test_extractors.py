from lawscraper import extractors


def test_extract_founded_year():
    assert extractors.extract_founded_year("Our firm was founded in 1998.") == 1998
    assert extractors.extract_founded_year("Serving clients since 2004") == 2004
    assert extractors.extract_founded_year("Established 1975 in Miami") == 1975
    assert extractors.extract_founded_year("Est. 2011") == 2011
    assert extractors.extract_founded_year("No year here") is None
    # implausible years ignored
    assert extractors.extract_founded_year("founded in 3025") is None


def test_extract_headcount():
    assert extractors.extract_headcount("We are a team of 28 dedicated professionals") == 28
    assert extractors.extract_headcount("Over 50 employees strong") == 50
    assert extractors.extract_headcount("no numbers") is None


def test_extract_lawyer_count():
    assert extractors.extract_lawyer_count("Our 9 attorneys fight for you") == 9
    assert extractors.extract_lawyer_count("a team of 5 lawyers") == 5
    assert extractors.extract_lawyer_count("great service") is None


def test_extract_practice_areas_canonicalises_pi_aliases():
    areas = extractors.extract_practice_areas(
        "We handle car accident and slip and fall cases, plus medical malpractice."
    )
    assert "personal injury" in areas          # inferred from aliases
    assert "car accident" in areas
    assert "medical malpractice" in areas


def test_extract_states_full_names_and_licensing():
    text = "Based in California. Licensed to practice in CA, NY and NV."
    states = extractors.extract_states(text)
    assert "ca" in states
    assert "ny" in states
    assert "nv" in states


def test_extract_states_avoids_false_positive_short_words():
    # "or", "in", "me" are English words, not states, here.
    states = extractors.extract_states("Call us in the morning or email me.")
    assert states == []
