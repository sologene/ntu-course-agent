from agent.agent import FUNCS, TOOLS
from agent.tools import check_clash, count_aus, check_prereqs, get_module, submit_timetable, list_indexes, to_minutes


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

def test_submit_rejects_late_class():
    result = submit_timetable([{"code": "CC0001", "index": "37551"}],
                                    "test", [], no_end_after="12:30")
    assert result["accepted"] is False
    assert any("20:50" in p for p in result["problems"])   

def test_list_indexes_not_before_removes_whole_index():
    result = list_indexes("SC1007", not_before="10:00")
    assert all(r["start"] >= "10:00" for r in result["rows"])

def test_to_minutes_formats():
    for t in ["10:00", "10am", "1000", 1000, "10:00 AM"]:
        assert to_minutes(t) == 600
    assert to_minutes("2:30pm") == 870

def test_list_indexes_full_day_name():
    assert list_indexes("CC0001", day="Monday")["total_indexes"] > 0

def test_submit_rejects_fake_index():
    # 10088 is an SC1007 index, not SC1002's
    result = submit_timetable([{"code": "SC1002", "index": "10088"}],
                                    "test", ["SC1001"])
    assert result["accepted"] is False
    assert any("has no index" in p for p in result["problems"])
def test_submit_rejects_free_day():
    # CC0001 82001 is a Monday tutorial
    result = submit_timetable([{"code": "CC0001", "index": "82001"}],
                                    "test", [], free_days=["MON"])
    assert result["accepted"] is False

def test_every_schema_has_a_function():
    schema_names = {t["function"]["name"] for t in TOOLS}
    assert schema_names == set(FUNCS), schema_names ^ set(FUNCS)

def test_list_indexes_avoid_days():
    assert list_indexes("MH1812", avoid_days=["FRI"])["total_indexes"] == 0
    assert list_indexes("CC0001", avoid_days=["FRI"])["total_indexes"] > 0

def test_list_indexes_fits_with():
    chosen = [{"code": "SC1007", "index": "10094"}]
    result = list_indexes("CC0001", not_before="14:00", fits_with=chosen)
    assert result["total_indexes"] > 0
    for idx in {r["idx"] for r in result["rows"]}:
        assert not check_clash(chosen + [{"code": "CC0001", "index": idx}])["clash"]

def test_submit_rejects_empty():
    assert submit_timetable([], "test", [])["accepted"] is False