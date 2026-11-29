"""Page tests for the rider-facing Live Finder prototype."""

from datetime import timedelta
import re

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from velib import config, feeds, poller

LIVE_FINDER_PAGE = str(config.APP_ROOT / "views" / "live_finder.py")
JARGON_RE = re.compile(r"\b(unaccounted|detector|poll|flag|flagged)\b", re.IGNORECASE)


def _visible_text(app) -> str:
    raw = "\n".join(block.value for block in app.markdown)
    no_style = re.sub(r"<style.*?</style>", " ", raw, flags=re.DOTALL | re.IGNORECASE)
    return re.sub(r"<[^>]+>", " ", no_style)


def _snap_row(ts, station_id, name, lat, lon, capacity, mechanical, ebike,
              docks_free, renting=True):
    return {
        "ts": pd.Timestamp(ts),
        "city": "paris",
        "station_id": station_id,
        "station_name": name,
        "lat": lat,
        "lon": lon,
        "capacity": capacity,
        "mechanical": mechanical,
        "ebike": ebike,
        "bikes": mechanical + ebike,
        "docks_free": docks_free,
        "disabled_bikes": None,
        "disabled_docks": None,
        "is_installed": True,
        "is_renting": renting,
        "is_returning": True,
        "last_reported": pd.Timestamp(ts),
    }


def _write_paris_snapshots(tmp_path, monkeypatch, rows):
    monkeypatch.setattr(poller, "SNAPSHOT_DIR", tmp_path)
    frame = pd.DataFrame(rows, columns=list(feeds.SNAPSHOT_COLUMNS))
    for col in ("capacity", "mechanical", "ebike", "bikes", "docks_free",
                "disabled_bikes", "disabled_docks"):
        frame[col] = frame[col].astype("Int32")
    for col in ("is_installed", "is_renting", "is_returning"):
        frame[col] = frame[col].astype(bool)
    poller.append_snapshot(frame)


@pytest.fixture
def synthetic_paris(tmp_path, monkeypatch):
    """Three central Paris stations across four recent 1-minute polls:
      - 2012 (closest): gap 12 held for 4 polls -> flagged by default rule
      - 2014 (nearest good): 14 bikes (10 mech, 4 ebike), 3 free, 3 unaccounted
      - 2015 (farther good): 8 bikes, 12 free, 0 unaccounted
    """
    now = pd.Timestamp.now(tz="UTC").floor("min")
    times = [now - timedelta(minutes=m) for m in (3, 2, 1, 0)]
    rows = []
    for ts in times:
        rows.extend([
            _snap_row(ts, "2012", "Choiseul - Quatre Septembre",
                      48.8691, 2.3347, 20, 4, 2, 2, renting=True),
            _snap_row(ts, "2014", "Daunou - Louis le Grand",
                      48.8691, 2.3325, 20, 10, 4, 3, renting=True),
            _snap_row(ts, "2015", "Louis le Grand - Italiens",
                      48.8705, 2.3341, 20, 6, 2, 12, renting=True),
        ])
    _write_paris_snapshots(tmp_path, monkeypatch, rows)
    st.cache_data.clear()
    return times


def _run_page(query_params=None):
    st.cache_data.clear()
    app = AppTest.from_file(LIVE_FINDER_PAGE)
    if query_params:
        for key, value in query_params.items():
            app.query_params[key] = value
    app.run(timeout=120)
    assert not app.exception
    return app


def test_map_screen_skips_flagged_station_and_shows_nearest_good(synthetic_paris):
    app = _run_page({"screen": "map"})
    md = "\n".join(block.value for block in app.markdown)
    assert "Nearest good station" in md
    assert "Daunou - Louis le Grand" in md
    assert "Likely broken bikes here" in md
    assert "3 docks look broken here — not counted" in md
    assert "About " in md and "min walk" in md
    assert "Checked " in md
    assert [b.label for b in app.button] == ["Route me there"]


def test_station_screen_renders_dock_grid_and_respects_station_param(synthetic_paris):
    app = _run_page({"screen": "station", "station": "2014"})
    md = "\n".join(block.value for block in app.markdown)
    assert "Daunou - Louis le Grand" in md
    assert "Docks right now" in md
    assert 'class="lf-dock m"' in md
    assert 'class="lf-dock e"' in md
    assert 'class="lf-dock f"' in md
    assert 'class="lf-dock u"' in md
    assert "of 20 docks" in md
    assert "<b>3</b> likely broken" in md
    assert "Grouped by type" not in md
    assert "the feed gives" not in md
    assert "3 docks look broken here — not counted" in md
    assert [b.label for b in app.button] == ["Route me there"]


def test_rider_screens_contain_no_project_jargon(synthetic_paris):
    for params in (
        {"screen": "map"},
        {"screen": "map", "station": "2012"},
        {"screen": "station", "station": "2014"},
        {"screen": "report", "station": "2014"},
    ):
        app = _run_page(params)
        visible = _visible_text(app)
        assert not JARGON_RE.search(visible), f"jargon in {params}: {visible}"


def test_station_screen_switches_when_another_station_is_requested(synthetic_paris):
    app = _run_page({"screen": "station", "station": "2015"})
    md = "\n".join(block.value for block in app.markdown)
    assert "Louis le Grand - Italiens" in md
    assert "Daunou - Louis le Grand" not in md


def test_report_screen_renders_one_tap_flow_and_chips(synthetic_paris):
    app = _run_page({"screen": "report", "station": "2014"})
    md = "\n".join(block.value for block in app.markdown)
    assert "Bike at dock 4" in md
    assert "You just took this bike" in md
    labels = [b.label for b in app.button]
    assert "This bike doesn't work" in labels
    assert "It's fine, ride on" in labels
    for chip in ("Flat tyre", "Brakes", "Chain", "Battery", "Saddle", "Other"):
        assert chip in labels
