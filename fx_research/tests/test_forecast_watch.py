import pandas as pd
import pytest

from src.coverage import reference_rows, window
from src.daily import ZONE
from src.forecast_watch import classify


@pytest.mark.parametrize(
    "d,bars,m,expected",
    [
        (1, 30, 0, "conflict"),
        (-1, 30, 1, "agree"),
        (1, 30, -1, "conflict"),
        (0, 30, 1, "neutral"),
        (1, 6, 1, "unknown"),
    ],
)
def test_policy(d, bars, m, expected):
    assert (
        classify({"direction": d, "path": {"bars": bars, "median_atr": m}}) == expected
    )


def test_metals_break():
    h = pd.DataFrame(
        1.0,
        index=pd.date_range(
            "2025-01-05 19:00", periods=23, freq="h", tz=ZONE
        ).tz_convert("UTC"),
        columns=["Open", "High", "Low", "Close"],
    )
    assert len(window(h, ZONE, "17h", "1h", 23)) == 1
    h.loc[h.index[0] - pd.Timedelta(hours=1)] = 1.0
    assert window(h, ZONE, "17h", "1h", 23).empty


def test_copper_cash_only():
    t = "LME Copper Cash-Settlement<tr><td>02. January 2025</td><td>30</td><td>8,700</td><td>8,720</td></tr>"
    assert next(iter(reference_rows(t, False)))[1] == 8700
