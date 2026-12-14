from agent.tools import check_clash, count_aus, check_prereqs, get_module, submit_timetable, list_indexes


# --- Original 6 tests ---

def test_count_aus():
    assert count_aus(["SC1007", "MH1812", "CC0001"])["total_au"] == 8.0


def test_clash_found():
    result = check_clash([{"code": "CC0001", "index": "82001"},
                          {"code": "CC0003", "index": "82501"}])
    assert result["clash"] is True


def test_same_module_never_clashes():
    result = check_clash([{"code": "SC1007", "index": "10088"}])
    assert result["clash"] is False


def test_prereqs_missing():
    result = check_prereqs("SC2001", ["SC1007"])
    assert result["ok"] is False
    assert "MH1812" in result["missing"]


def test_prereqs_met():
    assert check_prereqs("SC2001", ["MH1812", "SC1007"])["ok"] is True


def test_unknown_module():
    assert "error" in get_module("XX9999")


# --- New tests (Sun 13 Dec) ---

def test_submit_rejects_clash():
    result = submit_timetable(
        [{"code": "CC0001", "index": "82001"}, {"code": "CC0003", "index": "82501"}],
        "test", ["SC1003"])
    assert result["accepted"] is False
    assert "clashes with" in result["problems"][0]


def test_submit_rejects_low_aus():
    result = submit_timetable(
        [{"code": "CC0001", "index": "82003"}],
        "test", [], au_min=19)
    assert result["accepted"] is False
    assert result["total_au"] == 2.0


def test_list_indexes_capped():
    result = list_indexes("CC0001")              # 142 indexes, should be capped
    assert result["total_indexes"] > 20
    assert len({r["idx"] for r in result["rows"]}) == 20
    assert result["note"] != ""


def test_list_indexes_day_filter():
    result = list_indexes("CC0001", day="mon")
    assert all(r["day"] == "MON" for r in result["rows"])