from app.data import load_catalog


def test_catalog_loads():
    cat = load_catalog()
    assert len(cat.rules) == 6
    assert cat.states_for("nursing") == ["CA", "FL", "TX"]
    assert cat.states_for("real_estate") == ["CA", "FL", "TX"]


def test_all_referenced_topics_exist():
    cat = load_catalog()
    used = set()
    for rule in cat.rules.values():
        used |= {t["topic_id"] for t in rule["mandatory_topics"]}
    for course in cat.courses:
        used |= set(course["topics"])
    for preset in cat.presets:
        for credit in preset["credits"]:
            used |= set(credit["topics"])
    assert used - set(cat.topics) == set()


def test_every_mandatory_topic_has_a_course():
    cat = load_catalog()
    for (profession, state), rule in cat.rules.items():
        for t in rule["mandatory_topics"]:
            assert any(
                c["profession"] == profession
                and t["topic_id"] in c["topics"]
                and state in c["states_approved"]
                for c in cat.courses
            ), f"no course for {profession} {state} {t['topic_id']}"
