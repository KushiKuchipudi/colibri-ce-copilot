from app.data import load_catalog
from app.uploads import parse_credits_csv, parse_credits_json

CAT = load_catalog()
HEADER = "title,provider,completed_on,hours,topics,states_valid\n"


def test_parse_csv_valid():
    text = HEADER + (
        "Sepsis Basics,Colibri,2026-03-01,3,general,any\n"
        "FL Laws,Colibri,2026-04-01,2,fl_laws_rules;general,FL\n"
    )
    credits, errors = parse_credits_csv(text, CAT)
    assert errors == []
    assert len(credits) == 2
    assert credits[0]["hours"] == 3.0
    assert credits[1]["topics"] == ["fl_laws_rules", "general"]
    assert credits[1]["states_valid"] == ["FL"]
    assert credits[0]["states_valid"] == "any"
    assert credits[0]["id"] == "upl-1"


def test_parse_csv_row_errors():
    text = HEADER + (
        "Bad hours,X,2026-03-01,-1,general,any\n"
        "Bad date,X,2026-13-01,2,general,any\n"
        "Bad topic,X,2026-03-01,2,astrology,any\n"
        "Good,X,2026-03-01,2,general,any\n"
    )
    credits, errors = parse_credits_csv(text, CAT)
    assert [c["title"] for c in credits] == ["Good"]
    assert len(errors) == 3
    assert errors[0].startswith("Row 2:") and "hours" in errors[0]
    assert errors[1].startswith("Row 3:") and "date" in errors[1]
    assert errors[2].startswith("Row 4:") and "astrology" in errors[2]


def test_parse_csv_missing_columns():
    credits, errors = parse_credits_csv("title,hours\nX,2\n", CAT)
    assert credits == []
    assert "Missing column" in errors[0]


def test_parse_json_list():
    text = '[{"title": "A", "completed_on": "2026-01-01", "hours": 2, "topics": ["general"]}]'
    credits, errors = parse_credits_json(text, CAT)
    assert errors == []
    assert credits[0]["states_valid"] == "any"


def test_parse_csv_nan_hours_rejected():
    text = HEADER + "Nan,X,2026-03-01,nan,general,any\nInf,X,2026-03-01,inf,general,any\nGood,X,2026-03-01,2,general,any\n"
    credits, errors = parse_credits_csv(text, CAT)
    assert [c["title"] for c in credits] == ["Good"]
    assert len(errors) == 2
