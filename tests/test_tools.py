from agent.tools import check_clash, count_aus, check_prereqs, get_module, submit_timetable, list_indexes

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