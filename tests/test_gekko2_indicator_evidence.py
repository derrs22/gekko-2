from decimal import Decimal
import pytest

from gekko2.indicator_evidence import CATALOG, chart_overlays, indicator_evidence
from gekko2.local_api import PaperWorkspace
from gekko2.paper_desk import DeskBlocked
from tests.test_gekko2_paper_research import ready, run, promote


def candles(count=200, flat=False):
    return [{"at":"2026-09-30T21:00:00+00:00","open":str(100 if flat else 100+i),
             "high":str(100 if flat else 101+i),"low":str(100 if flat else 99+i),
             "close":str(100 if flat else 100+i),"volume":"1000"} for i in range(count)]


def test_linear_series_matches_known_indicator_values():
    results = {r["id"]:r for r in indicator_evidence(candles(),list(CATALOG))}
    assert all(r["status"] == "calculated" for i,r in results.items() if i != "vwap")
    def value(i,key="value"):
        return Decimal(results[i]["values"][key])
    assert value("sma") == Decimal("289.5")
    assert value("ema") == Decimal("274.5")
    assert value("rsi") == 100 and value("atr") == 2
    assert value("volume_sma") == 1000 and value("obv") == 199000
    assert value("macd","macd") == value("macd","signal") == 7
    assert value("macd","histogram") == 0
    assert value("adx","adx") == 100 and value("adx","plus_di") == 50 and value("adx","minus_di") == 0
    assert value("stochastic","fast_k") == Decimal("93.33333333")
    assert value("ichimoku","conversion") == 295 and value("ichimoku","base") == Decimal("286.5")
    assert value("ichimoku","projected_span_b") == Decimal("273.5")
    assert value("supertrend") == 293 and value("supertrend","direction") == 1
    assert abs(value("roc","percent") - Decimal(1200)/287) < Decimal("0.00000001")
    deviation = (Decimal("33.25").sqrt()*2)
    assert abs(value("bollinger","upper")-(Decimal("289.5")+deviation)) < Decimal("0.00000001")


def test_missing_candles_warmup_zero_range_and_volume_are_explicit():
    flat = indicator_evidence(candles(flat=True),list(CATALOG))
    for result in flat:
        if result["status"] == "calculated":
            assert all(Decimal(v).is_finite() for v in result["values"].values())
    assert next(r for r in flat if r["id"]=="rsi")["values"]["value"] == "0.00000000"
    close_only = [{k:v for k,v in row.items() if k not in ("open","high","low")} for row in candles()]
    for result in indicator_evidence(close_only,["atr","adx","stochastic","supertrend","ichimoku"]):
        assert result["status"] == "unavailable" and "OHLC" in result["reason"]
    assert indicator_evidence(candles(20),["ema","macd","adx","ichimoku"])[0]["status"] == "unavailable"
    assert "intraday" in indicator_evidence(candles(),["vwap"])[0]["reason"]


def test_atr_includes_gaps_and_supertrend_flips():
    rows = candles(15)
    for key in ("open","high","low","close"):
        rows[-1][key] = str(Decimal(rows[-1][key])+20)
    result = indicator_evidence(rows,["atr"])[0]
    assert abs(Decimal(result["values"]["value"])-Decimal(48)/14) < Decimal("0.00000001")
    rows = candles(100)
    for key in ("open","high","low","close"):
        rows[-1][key] = str(Decimal(rows[-1][key])-50)
    result = indicator_evidence(rows,["supertrend"])[0]
    assert result["values"]["direction"] == "-1.00000000"


def test_selection_persists_freezes_evidence_and_invalidates_old_approved_draft(tmp_path):
    state = ready(tmp_path)
    state.save_library({"version":1,"selected":["trend"],"indicators":["sma","rsi","atr","vwap"]})
    restored = PaperWorkspace(tmp_path / "research.db")
    assert restored.library()["indicators"] == ["atr","rsi","sma","vwap"]
    result,_ = run(restored)
    evidence = result["indicatorEvidence"][0]
    assert evidence["symbol"] == "AAPL" and evidence["historyId"]
    assert {i["id"]:i["status"] for i in evidence["indicators"]} == {"sma":"calculated","rsi":"calculated","atr":"unavailable","vwap":"unavailable"}
    draft = promote(restored,result)["desk"]["proposals"][0]
    restored.decide_review({"id":draft["id"],"version":restored.reviews()["version"],"decision":"approved"})
    restored.save_library({"version":2,"selected":["trend"],"indicators":["ema"]})
    with pytest.raises(DeskBlocked,match="Configuration changed"):
        restored.desk_action("execute", {"id":draft["id"]})
    stored = restored.events.find("research-run:personal:test-run").payload
    assert stored["indicatorEvidence"] == result["indicatorEvidence"]
    for invalid in (["unknown"],["sma","sma"],[None],"sma"):
        with pytest.raises(ValueError):
            restored.save_library({"version":3,"selected":["trend"],"indicators":invalid})
    assert restored.library()["version"] == 3
    restored.save_library({"version":3,"selected":["trend","breakout"]})
    assert restored.library()["indicators"] == ["ema"]


def test_chart_overlays_share_research_values_without_future_data_or_range_reseeding():
    rows = candles(100)
    for index, row in enumerate(rows):
        row["at"] = str(index)
        row["close"] = str(100 + index % 17 + index / 10)
    before = [dict(row) for row in rows]
    overlays = chart_overlays(rows, ["rsi", "ema", "sma"])
    assert [item["id"] for item in overlays] == ["sma", "ema"]
    for overlay in overlays:
        period = CATALOG[overlay["id"]].default_parameters["period"]
        assert overlay["period"] == period
        assert len(overlay["points"]) == len(rows)-period+1
        assert overlay["points"][0]["at"] == rows[period-1]["at"]
        for point in overlay["points"]:
            prefix = rows[:int(point["at"])+1]
            expected = indicator_evidence(prefix, [overlay["id"]])[0]["values"]["value"]
            assert point["value"] == expected
        assert chart_overlays(rows[:75], [overlay["id"]])[0]["points"] == overlay["points"][:75-period+1]
    ema = overlays[1]["points"][-1]["value"]
    assert ema != indicator_evidence(rows[-63:], ["ema"])[0]["values"]["value"]
    assert rows == before
    assert chart_overlays(rows, ["rsi", "vwap"]) == []


def test_chart_overlay_warmup_is_explicit_and_never_filled_with_zero():
    for rows in ([], candles(19)):
        overlays = chart_overlays(rows, ["sma", "ema"])
        assert all(item["status"] == "unavailable" and item["reason"] and not item["points"] for item in overlays)
    overlays = chart_overlays(candles(20), ["sma", "ema"])
    assert overlays[0]["points"] == [{"at": candles(20)[-1]["at"], "value": "109.50000000"}]
    assert overlays[1]["status"] == "unavailable" and overlays[1]["points"] == []
