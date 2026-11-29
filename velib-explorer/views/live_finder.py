"""Live Finder (prototype): rider-facing mobile screens built on the live Paris
feed and the broken-bike detector's default flagging rule.

Three phone-sized screens, selected by `?screen=map|station|report` (and an
optional `?station=<station_id>`):
  - map:     nearby stations around central Paris, flagged ones hatched as
             likely broken, plus the nearest good station card.
  - station: one station's counts and dock-type grid (hatched for unaccounted
             docks so it stays legible in black-and-white print).
  - report:  one-tap post-unlock fault report with optional fault chips.
"""

from html import escape
import math
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from velib import config, detect, geo, ui  # noqa: E402

CITY = "paris"
SCREENS = ("map", "station", "report")

# Default rider position: Rue Saint-Augustin / Rue de Choiseul, between
# Choiseul - Quatre Septembre and Opéra.
DEFAULT_YOU_LAT = 48.8690
DEFAULT_YOU_LON = 2.3346

WALK_METRES_PER_MIN = 75.0      # ~4.5 km/h straight-line walking pace
DEFAULT_DOCK_NUMBER = 4
REPORT_REASONS = ("Flat tyre", "Brakes", "Chain", "Battery", "Saddle", "Other")

MAP_WIDTH = 398
MAP_HEIGHT = 424
MAP_ZOOM = 16
TILE_SIZE = 256
TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"

st.set_page_config(
    page_title="Live Finder",
    page_icon=ui.PAGE_ICON,
    layout="centered",
    initial_sidebar_state="collapsed",
)
ui.apply_theme()

LIVE_FINDER_CSS = """
<style>
/* Phone-first single-column frame using velib.themes tokens only. */
[data-testid="stMainBlockContainer"], .block-container {
  max-width: 430px !important;
  padding: 0.7rem 0.9rem 1.2rem !important;
  margin: 0 auto !important;
}
[data-testid="stVerticalBlock"] { gap: 0.65rem !important; }
[data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
[data-testid="stMarkdownContainer"] p { max-width: none; }
[data-testid="stElementContainer"]:has([data-testid="stMarkdownContainer"] > style:only-child) {
  display: none !important;
}
[data-testid="stDecoration"] { display: none !important; }
@media (max-width: 520px) {
  [data-testid="stHeader"],
  [data-testid="stToolbar"],
  [data-testid="stSidebar"],
  [data-testid="stSidebarCollapsedControl"],
  [data-testid="stExpandSidebarButton"],
  [data-testid="stLogo"] {
    display: none !important;
  }
  [data-testid="stMainBlockContainer"], .block-container {
    padding-top: 0.65rem !important;
  }
}

/* Top bar */
.lf-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.1rem 0.1rem 0.25rem;
}
.lf-brand {
  display: flex;
  flex-direction: column;
  gap: 0.05rem;
}
.lf-brand-title {
  font-family: var(--display);
  font-weight: 700;
  font-size: 1.22rem;
  line-height: 1.1;
  letter-spacing: -0.015em;
  color: var(--text);
}
.lf-brand-sub {
  font-size: 0.78rem;
  color: var(--muted);
  line-height: 1.15;
}
.lf-back {
  font-family: var(--body);
  font-size: 0.92rem;
  font-weight: 600;
  color: var(--text);
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}
.lf-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.38rem;
  padding: 0.28rem 0.65rem;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--text);
  font-size: 0.78rem;
  font-weight: 600;
  white-space: nowrap;
}
.lf-pill-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--ok);
  flex-shrink: 0;
}
.lf-pill-dot.delayed { background: var(--caution); }
.lf-pill-dot.stale { background: var(--fault); border-radius: 1px; }

/* Street map card */
.lf-map-frame {
  position: relative;
  width: 100%;
  height: 424px;
  border-radius: 14px;
  border: 1.5px solid var(--line);
  background: var(--raised);
  overflow: hidden;
  box-shadow: 0 2px 10px color-mix(in srgb, var(--text) 8%, transparent);
}
.lf-map-stage {
  position: absolute;
  width: 398px;
  height: 424px;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
}
.lf-tile {
  position: absolute;
  width: 256px;
  height: 256px;
  max-width: none !important;
  display: block;
  pointer-events: none;
  user-select: none;
  filter: saturate(0.22) brightness(1.06) contrast(0.94);
}
.lf-map-legend {
  position: absolute;
  top: 10px;
  left: 10px;
  z-index: 25;
  display: inline-flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0.3rem 0.65rem;
  border-radius: 999px;
  background: color-mix(in srgb, var(--surface) 94%, transparent);
  border: 1px solid var(--line);
  font-size: 0.74rem;
  font-weight: 600;
  color: var(--text);
  box-shadow: 0 1px 4px color-mix(in srgb, var(--text) 10%, transparent);
}
.lf-leg-item {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
}
.lf-leg-dot {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  display: inline-block;
  border: 1.5px solid var(--surface);
  box-shadow: 0 0 0 1px var(--line);
}
.lf-leg-dot.good { background: var(--note); }
.lf-leg-dot.flag {
  background: repeating-linear-gradient(
    135deg,
    var(--muted) 0 2.5px,
    var(--surface) 2.5px 5px
  );
  border: 1.5px solid var(--text);
  box-shadow: none;
}
.lf-attrib {
  position: absolute;
  right: 8px;
  bottom: 6px;
  z-index: 20;
  padding: 1px 5px;
  border-radius: 4px;
  background: color-mix(in srgb, var(--surface) 84%, transparent);
  color: var(--muted);
  font-size: 0.64rem;
}

/* Map markers */
.lf-walk-line {
  position: absolute;
  height: 0;
  border-top: 2.5px dashed var(--accent);
  transform-origin: 0 50%;
  z-index: 8;
  opacity: 0.72;
  pointer-events: none;
}
.lf-you {
  position: absolute;
  transform: translate(-50%, -50%);
  z-index: 16;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.lf-you-halo {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: color-mix(in srgb, var(--note) 22%, transparent);
  display: flex;
  align-items: center;
  justify-content: center;
}
.lf-you-dot {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--text);
  border: 2.5px solid var(--surface);
  box-shadow: 0 1px 4px color-mix(in srgb, var(--text) 35%, transparent);
}
.lf-you-label {
  margin-top: 2px;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--text);
  color: var(--surface);
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.01em;
  line-height: 1.3;
}
.lf-pin {
  position: absolute;
  transform: translate(-50%, -50%);
  z-index: 12;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.lf-pin-circle {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--note);
  color: var(--surface);
  border: 2.5px solid var(--surface);
  box-shadow: 0 2px 6px color-mix(in srgb, var(--text) 28%, transparent);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 0.85rem;
  line-height: 1;
}
.lf-pin.selected { z-index: 18; }
.lf-pin.selected .lf-pin-circle {
  width: 40px;
  height: 40px;
  background: var(--accent);
  font-size: 1rem;
  border: 3px solid var(--surface);
  box-shadow:
    0 0 0 3px var(--accent),
    0 4px 10px color-mix(in srgb, var(--text) 32%, transparent);
}
.lf-pin-tag {
  margin-top: 5px;
  padding: 2px 7px;
  border-radius: 6px;
  background: var(--surface);
  border: 1.5px solid var(--text);
  color: var(--text);
  font-size: 0.7rem;
  font-weight: 700;
  white-space: nowrap;
  box-shadow: 0 2px 5px color-mix(in srgb, var(--text) 16%, transparent);
}
.lf-pin.flagged { z-index: 17; }
.lf-pin.flagged .lf-pin-circle {
  width: 34px;
  height: 34px;
  background: repeating-linear-gradient(
    135deg,
    var(--muted) 0 3.5px,
    var(--surface) 3.5px 7px
  );
  border: 2.5px solid var(--text);
  color: var(--text);
  box-shadow: 0 2px 6px color-mix(in srgb, var(--text) 22%, transparent);
}
.lf-pin-bang {
  width: 17px;
  height: 17px;
  border-radius: 50%;
  background: var(--surface);
  border: 1.5px solid var(--text);
  color: var(--text);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.76rem;
  font-weight: 800;
  line-height: 1;
}
.lf-flag-callout {
  position: absolute;
  bottom: calc(100% + 7px);
  left: 50%;
  transform: translateX(-26%);
  padding: 5px 9px;
  border-radius: 8px;
  background: var(--surface);
  border: 1.5px solid var(--text);
  border-left: 4px solid var(--fault);
  color: var(--text);
  font-size: 0.72rem;
  line-height: 1.25;
  white-space: nowrap;
  box-shadow: 0 2px 8px color-mix(in srgb, var(--text) 18%, transparent);
}
.lf-flag-callout b { display: block; font-weight: 700; color: var(--text); }
.lf-flag-callout span { color: var(--muted); font-weight: 500; }
.lf-pin.oos .lf-pin-circle {
  width: 26px;
  height: 26px;
  background: var(--surface);
  color: var(--muted);
  border: 2px dashed var(--muted);
  font-size: 0.75rem;
}

/* Cards */
.lf-card {
  background: var(--surface);
  border: 1.5px solid var(--line);
  border-radius: 14px;
  padding: 0.95rem 1.05rem 1rem;
  box-shadow: 0 2px 8px color-mix(in srgb, var(--text) 6%, transparent);
}
.lf-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-bottom: 0.35rem;
}
.lf-kicker {
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: color-mix(in srgb, var(--ok) 72%, var(--text));
}
.lf-kicker.warn { color: var(--fault-ink); }
.lf-walk-badge {
  display: inline-flex;
  align-items: center;
  padding: 0.2rem 0.58rem;
  border-radius: 999px;
  background: var(--raised);
  color: var(--text);
  font-size: 0.79rem;
  font-weight: 600;
  white-space: nowrap;
}
.lf-station-name {
  font-family: var(--display);
  font-weight: 700;
  font-size: 1.32rem;
  line-height: 1.2;
  color: var(--text);
  margin: 0 0 0.7rem;
}
.lf-station-name.lg { font-size: 1.48rem; margin-bottom: 0.35rem; }
.lf-meta-line {
  font-size: 0.92rem;
  color: var(--muted);
  font-weight: 500;
  margin-bottom: 0.75rem;
}
.lf-counts {
  display: grid;
  grid-template-columns: 1.25fr 1fr;
  gap: 0.65rem;
  margin-bottom: 0.75rem;
}
.lf-stat {
  background: var(--ground);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 0.65rem 0.8rem;
}
.lf-stat-num {
  font-family: var(--display);
  font-weight: 700;
  font-size: 1.8rem;
  line-height: 1.05;
  color: var(--text);
}
.lf-stat-label {
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--text);
  margin-top: 0.15rem;
}
.lf-stat-sub {
  font-size: 0.76rem;
  color: var(--muted);
  margin-top: 0.12rem;
}

/* Honest broken-dock callout strip */
.lf-notice {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.52rem 0.72rem;
  border-radius: 9px;
  border: 1px solid var(--line);
  border-left: 3.5px solid var(--caution);
  background: var(--ground);
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--text);
  margin-bottom: 0.65rem;
}
.lf-notice.flagged {
  border-left-color: var(--fault);
  border-color: var(--fault);
}
.lf-hatch-swatch {
  width: 15px;
  height: 15px;
  border-radius: 3px;
  flex-shrink: 0;
  background: repeating-linear-gradient(
    135deg,
    var(--fault) 0 3px,
    var(--surface) 3px 6px
  );
  border: 1.5px solid var(--fault);
}
.lf-checked {
  font-size: 0.8rem;
  color: var(--muted);
  font-weight: 500;
}

/* Station screen dock grid */
.lf-section-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.6rem;
}
.lf-section-title {
  font-family: var(--display);
  font-weight: 700;
  font-size: 1rem;
  color: var(--text);
}
.lf-section-sub {
  font-size: 0.8rem;
  color: var(--muted);
  font-weight: 500;
}
.lf-dock-grid {
  display: grid;
  grid-template-columns: repeat(8, 1fr);
  gap: 6px;
  margin-bottom: 0.85rem;
}
.lf-dock {
  aspect-ratio: 1 / 1.08;
  border-radius: 7px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--mono);
  font-weight: 700;
  font-size: 0.82rem;
  line-height: 1;
}
.lf-dock.m {
  background: var(--ok);
  color: var(--surface);
  border: 1.5px solid var(--ok);
}
.lf-dock.e {
  background: var(--note);
  color: var(--surface);
  border: 1.5px solid var(--text);
  box-shadow: inset 0 0 0 1.5px var(--surface);
}
.lf-dock.f {
  background: var(--surface);
  color: var(--muted);
  border: 1.5px solid color-mix(in srgb, var(--muted) 70%, var(--line));
}
.lf-dock.u {
  background: repeating-linear-gradient(
    135deg,
    var(--fault) 0 4px,
    var(--surface) 4px 8px
  );
  border: 1.5px solid var(--fault);
  color: var(--text);
}
.lf-dock.u span {
  width: 17px;
  height: 17px;
  border-radius: 50%;
  background: var(--surface);
  border: 1px solid var(--fault);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.68rem;
  font-weight: 800;
  color: var(--fault-ink);
}
.lf-dock-legend {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.45rem 0.75rem;
  padding-top: 0.65rem;
  border-top: 1px solid var(--line);
  margin-bottom: 0;
}
.lf-dleg {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.82rem;
  color: var(--text);
  font-weight: 500;
}
.lf-dleg b { font-weight: 700; }
.lf-dleg-box {
  width: 18px;
  height: 18px;
  border-radius: 4px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--mono);
  font-size: 0.65rem;
  font-weight: 700;
}
.lf-dleg-box.m { background: var(--ok); color: var(--surface); }
.lf-dleg-box.e {
  background: var(--note);
  color: var(--surface);
  border: 1.5px solid var(--text);
  box-shadow: inset 0 0 0 1px var(--surface);
}
.lf-dleg-box.f {
  background: var(--surface);
  border: 1.5px solid color-mix(in srgb, var(--muted) 70%, var(--line));
}
.lf-dleg-box.u {
  background: repeating-linear-gradient(
    135deg,
    var(--fault) 0 3px,
    var(--surface) 3px 6px
  );
  border: 1.5px solid var(--fault);
}

/* Report screen */
.lf-report-hero {
  background: var(--surface);
  border: 1.5px solid var(--line);
  border-radius: 14px;
  padding: 1.25rem 1.15rem 1.2rem;
  margin-top: 0.2rem;
}
.lf-report-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.78rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted);
  margin-bottom: 0.55rem;
}
.lf-report-title {
  font-family: var(--display);
  font-weight: 700;
  font-size: 1.75rem;
  line-height: 1.15;
  color: var(--text);
  margin: 0 0 0.35rem;
}
.lf-report-sub {
  font-size: 1.08rem;
  font-weight: 500;
  color: var(--muted);
  margin: 0;
}
.lf-chips-label {
  font-size: 0.92rem;
  font-weight: 600;
  color: var(--text);
  margin: 0.4rem 0 0.05rem;
}
.lf-chips-hint {
  font-size: 0.8rem;
  color: var(--muted);
  margin: 0 0 0.2rem;
}

/* Generous mobile tap targets for Streamlit buttons */
.st-key-lf_cta .stButton > button {
  width: 100% !important;
  min-height: 54px !important;
  border-radius: 12px !important;
  background: var(--accent) !important;
  color: var(--surface) !important;
  border: 1.5px solid var(--accent) !important;
}
.st-key-lf_cta .stButton > button p,
.st-key-lf_cta .stButton > button span {
  color: var(--surface) !important;
  font-size: 1.06rem !important;
  font-weight: 700 !important;
  letter-spacing: -0.005em;
}
.st-key-lf_cta .stButton > button:hover {
  opacity: 0.92;
}
.st-key-lf_broken_btn .stButton > button {
  width: 100% !important;
  min-height: 70px !important;
  border-radius: 14px !important;
  background: var(--fault) !important;
  color: var(--surface) !important;
  border: 2px solid var(--fault) !important;
  box-shadow: 0 3px 10px color-mix(in srgb, var(--fault) 28%, transparent);
}
.st-key-lf_broken_btn .stButton > button p,
.st-key-lf_broken_btn .stButton > button span {
  color: var(--surface) !important;
  font-size: 1.22rem !important;
  font-weight: 700 !important;
}
.st-key-lf_broken_btn .stButton > button:hover {
  opacity: 0.93;
}
.st-key-lf_chips [data-testid="stHorizontalBlock"] {
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  gap: 0.65rem !important;
}
.st-key-lf_chips [data-testid="stColumn"] {
  width: 50% !important;
  min-width: 0 !important;
  flex: 1 1 0 !important;
}
.st-key-lf_chips .stButton > button {
  width: 100% !important;
  min-height: 50px !important;
  border-radius: 999px !important;
  background: var(--surface) !important;
  color: var(--text) !important;
  border: 1.5px solid color-mix(in srgb, var(--muted) 60%, var(--line)) !important;
}
.st-key-lf_chips .stButton > button p,
.st-key-lf_chips .stButton > button span {
  color: var(--text) !important;
  font-size: 0.98rem !important;
  font-weight: 600 !important;
}
.st-key-lf_chips .stButton > button[kind="primary"] {
  background: var(--text) !important;
  color: var(--surface) !important;
  border-color: var(--text) !important;
}
.st-key-lf_chips .stButton > button[kind="primary"] p,
.st-key-lf_chips .stButton > button[kind="primary"] span {
  color: var(--surface) !important;
}
.st-key-lf_fine_btn .stButton > button {
  width: 100% !important;
  min-height: 56px !important;
  border-radius: 12px !important;
  background: var(--surface) !important;
  color: var(--text) !important;
  border: 1.5px solid var(--text) !important;
}
.st-key-lf_fine_btn .stButton > button p,
.st-key-lf_fine_btn .stButton > button span {
  color: var(--text) !important;
  font-size: 1.04rem !important;
  font-weight: 700 !important;
}
.lf-confirm {
  background: var(--surface);
  border: 1.5px solid var(--line);
  border-left: 4px solid var(--ok);
  border-radius: 10px;
  padding: 0.7rem 0.9rem;
  font-size: 0.92rem;
  font-weight: 600;
  color: var(--text);
}
.lf-confirm.fault { border-left-color: var(--fault); }
</style>
"""

EMBED_CSS = """
<style>
[data-testid="stHeader"],
[data-testid="stToolbar"],
[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"] {
  display: none !important;
}
[data-testid="stMainBlockContainer"], .block-container {
  padding-top: 0.55rem !important;
}
</style>
"""


def _query_param(name: str, default: str | None = None) -> str | None:
    value = st.query_params.get(name)
    if value is None:
        return default
    if isinstance(value, list):
        value = value[0] if value else default
    return str(value) if value is not None else default


def parse_screen(raw: str | None) -> str:
    screen = (raw or "map").strip().lower()
    return screen if screen in SCREENS else "map"


def parse_dock_number(raw: str | None) -> int:
    if raw is None:
        return DEFAULT_DOCK_NUMBER
    try:
        n = int(raw)
        return n if n >= 1 else DEFAULT_DOCK_NUMBER
    except (TypeError, ValueError):
        return DEFAULT_DOCK_NUMBER


def _latlon_to_world_px(lat: float, lon: float, zoom: int) -> tuple[float, float]:
    scale = (2 ** zoom) * TILE_SIZE
    x = (lon + 180.0) / 360.0 * scale
    lat_rad = math.radians(max(min(lat, 85.0511), -85.0511))
    y = (1.0 - math.log(math.tan(lat_rad) + 1.0 / math.cos(lat_rad)) / math.pi) / 2.0 * scale
    return x, y


def walk_minutes(dist_m: float) -> int:
    return max(1, int(round(float(dist_m) / WALK_METRES_PER_MIN)))


def distance_label(dist_m: float) -> str:
    dist_m = max(0.0, float(dist_m))
    if dist_m < 1000:
        rounded = max(10, int(round(dist_m, -1)))
        return f"{rounded} m"
    return f"{dist_m / 1000:.1f} km"


def walk_label(dist_m: float) -> str:
    return f"About {walk_minutes(dist_m)} min walk"


def checked_ago(as_of, now=None) -> tuple[str, str]:
    """(freshness_state, 'Checked N min ago') from the latest snapshot timestamp."""
    age = ui.data_age_seconds(as_of, now=now)
    if age is None:
        return "stale", "Time unavailable"
    if age <= ui.LIVE_WITHIN_SECONDS:
        state = "live"
    elif age <= ui.DELAYED_WITHIN_SECONDS:
        state = "delayed"
    else:
        state = "stale"
    seconds = max(0, int(age))
    if seconds < 90:
        return state, "Checked 1 min ago"
    if seconds < 90 * 60:
        return state, f"Checked {round(seconds / 60)} min ago"
    if seconds < 36 * 3600:
        return state, f"Checked {round(seconds / 3600)} h ago"
    return state, f"Checked {round(seconds / 86400)} d ago"


def broken_docks_notice(unaccounted: int, capacity: int, is_flagged: bool) -> str | None:
    if unaccounted <= 0:
        return None
    if is_flagged:
        return f"{unaccounted} of {capacity} docks look broken here — likely broken bikes"
    if unaccounted == 1:
        return "1 dock looks broken here — not counted"
    return f"{unaccounted} docks look broken here — not counted"


def build_station_frame(
    you_lat: float = DEFAULT_YOU_LAT,
    you_lon: float = DEFAULT_YOU_LON,
):
    """Latest Paris station table evaluated with the detector's default rule."""
    snaps, events, rates = ui.load_snapshot_data(CITY, ui.snapshot_mtime(CITY))
    if snaps.empty:
        return pd.DataFrame(), None
    as_of = pd.Timestamp(snaps["ts"].max())
    cf = detect.certainty_frame(
        snaps,
        events,
        rates,
        weight_gap=1.0,
        as_of=as_of,
        persist_gap=detect.DEFAULT_MIN_DOCKS,
    )
    cf = cf.dropna(subset=["lat", "lon"]).copy()
    if cf.empty:
        return cf, as_of

    seen = snaps[snaps["ts"] <= as_of]
    latest = (
        seen.sort_values("ts")
        .drop_duplicates("station_id", keep="last")
        .set_index("station_id")[["mechanical", "ebike", "docks_free"]]
    )
    cf = cf.join(latest, on="station_id")
    flagged_df = detect.dispatch_round(
        cf,
        detect.DEFAULT_MIN_PERSIST,
        min_docks=detect.DEFAULT_MIN_DOCKS,
    )
    cf["is_flagged"] = cf["station_id"].isin(set(flagged_df["station_id"]))
    cf["is_oos"] = detect.is_out_of_service(cf)
    cf["dist_m"] = geo.metres(you_lat, you_lon, cf["lat"], cf["lon"])
    return cf.sort_values("dist_m", kind="stable").reset_index(drop=True), as_of


def pick_station(cf: pd.DataFrame, requested_id: str | None = None):
    """Return (station_row, is_nearest_good) for the requested id or nearest good station."""
    if cf.empty:
        return None, False
    good = cf[~cf["is_flagged"] & ~cf["is_oos"] & (cf["bikes"].fillna(0) > 0)]
    nearest_good = good.iloc[0] if not good.empty else None
    if requested_id:
        match = cf[cf["station_id"].astype(str) == str(requested_id)]
        if not match.empty:
            row = match.iloc[0]
            is_nearest = (
                nearest_good is not None
                and str(row["station_id"]) == str(nearest_good["station_id"])
            )
            return row, is_nearest
    if nearest_good is not None:
        return nearest_good, True
    active = cf[~cf["is_oos"]]
    return (active.iloc[0] if not active.empty else cf.iloc[0]), False


def _short_station_label(name: str) -> str:
    return name.split(" - ")[0].strip() if " - " in name else name.strip()


def map_html(
    cf: pd.DataFrame,
    selected,
    you_lat: float = DEFAULT_YOU_LAT,
    you_lon: float = DEFAULT_YOU_LON,
) -> str:
    """Slippy-tile Paris street map with exact Web Mercator station pins."""
    sel_id = str(selected["station_id"])
    sel_lat, sel_lon = float(selected["lat"]), float(selected["lon"])
    # Frame around "You" with a slight north bias so Opéra / Quatre-Septembre
    # sit cleanly without crowding the bottom edge; if a distant station was
    # chosen explicitly, centre on that station instead.
    if float(selected["dist_m"]) <= 450:
        center_lat = you_lat + 0.00025
        center_lon = you_lon + 0.00010
    else:
        center_lat = sel_lat
        center_lon = sel_lon

    cx, cy = _latlon_to_world_px(center_lat, center_lon, MAP_ZOOM)
    origin_x = cx - MAP_WIDTH / 2.0
    origin_y = cy - MAP_HEIGHT / 2.0

    # Background Carto Positron @2x tiles
    tx_min = math.floor(origin_x / TILE_SIZE)
    tx_max = math.floor((origin_x + MAP_WIDTH) / TILE_SIZE)
    ty_min = math.floor(origin_y / TILE_SIZE)
    ty_max = math.floor((origin_y + MAP_HEIGHT) / TILE_SIZE)
    tiles = []
    for tx in range(tx_min, tx_max + 1):
        for ty in range(ty_min, ty_max + 1):
            left = tx * TILE_SIZE - origin_x
            top = ty * TILE_SIZE - origin_y
            src = TILE_URL.format(z=MAP_ZOOM, x=tx, y=ty)
            tiles.append(
                f'<img class="lf-tile" src="{src}" alt="" '
                f'style="left:{left:.1f}px;top:{top:.1f}px" />'
            )

    # Dashed straight-line walking indicator from You to selected station
    you_px, you_py = _latlon_to_world_px(you_lat, you_lon, MAP_ZOOM)
    you_x, you_y = you_px - origin_x, you_py - origin_y
    sel_px, sel_py = _latlon_to_world_px(sel_lat, sel_lon, MAP_ZOOM)
    sel_x, sel_y = sel_px - origin_x, sel_py - origin_y
    walk_line_html = ""
    if 0 <= you_x <= MAP_WIDTH and 0 <= you_y <= MAP_HEIGHT:
        dx = sel_x - you_x
        dy = sel_y - you_y
        length = math.hypot(dx, dy)
        if 10 < length < 360:
            angle = math.degrees(math.atan2(dy, dx))
            walk_line_html = (
                f'<div class="lf-walk-line" '
                f'style="left:{you_x:.1f}px;top:{you_y:.1f}px;'
                f'width:{length:.1f}px;transform:rotate({angle:.2f}deg)"></div>'
            )

    # Station pins inside the visible frame
    pins = []
    flagged_callout_shown = False
    for row in cf.itertuples():
        px, py = _latlon_to_world_px(float(row.lat), float(row.lon), MAP_ZOOM)
        x, y = px - origin_x, py - origin_y
        if not (20 <= x <= MAP_WIDTH - 20 and 42 <= y <= MAP_HEIGHT - 22):
            continue
        is_sel = str(row.station_id) == sel_id
        bikes = ui._count(row.bikes)
        unacc = ui._count(row.broken_estimate)
        cap = ui._count(row.capacity)

        if bool(row.is_oos):
            pins.append(
                f'<div class="lf-pin oos" style="left:{x:.1f}px;top:{y:.1f}px">'
                '<div class="lf-pin-circle">&ndash;</div></div>'
            )
        elif bool(row.is_flagged):
            callout = ""
            if not flagged_callout_shown:
                flagged_callout_shown = True
                short = escape(_short_station_label(str(row.station_name)))
                callout = (
                    '<div class="lf-flag-callout">'
                    '<b>Likely broken bikes here</b>'
                    f'<span>{short} &middot; {unacc} of {cap} docks</span>'
                    '</div>'
                )
            cls = "lf-pin flagged selected" if is_sel else "lf-pin flagged"
            pins.append(
                f'<div class="{cls}" style="left:{x:.1f}px;top:{y:.1f}px">'
                '<div class="lf-pin-circle"><span class="lf-pin-bang">!</span></div>'
                f'{callout}</div>'
            )
        else:
            cls = "lf-pin selected" if is_sel else "lf-pin"
            tag = (
                f'<div class="lf-pin-tag">{escape(_short_station_label(str(row.station_name)))}</div>'
                if is_sel
                else ""
            )
            pins.append(
                f'<div class="{cls}" style="left:{x:.1f}px;top:{y:.1f}px">'
                f'<div class="lf-pin-circle">{bikes}</div>{tag}</div>'
            )

    you_html = ""
    if 16 <= you_x <= MAP_WIDTH - 16 and 16 <= you_y <= MAP_HEIGHT - 26:
        you_html = (
            f'<div class="lf-you" style="left:{you_x:.1f}px;top:{you_y:.1f}px">'
            '<div class="lf-you-halo"><div class="lf-you-dot"></div></div>'
            '<div class="lf-you-label">You</div></div>'
        )

    legend_html = (
        '<div class="lf-map-legend">'
        '<span class="lf-leg-item"><i class="lf-leg-dot good"></i>Bikes</span>'
        '<span class="lf-leg-item"><i class="lf-leg-dot flag"></i>Likely broken</span>'
        '</div>'
    )
    attrib_html = '<div class="lf-attrib">&copy; OpenStreetMap</div>'

    return (
        '<div class="lf-map-frame">'
        f'{legend_html}'
        '<div class="lf-map-stage">'
        f'{"".join(tiles)}{walk_line_html}{"".join(pins)}{you_html}'
        '</div>'
        f'{attrib_html}'
        '</div>'
    )


def dock_grid_html(mechanical: int, ebike: int, free: int, unaccounted: int) -> str:
    """Grid of one tile per dock, shaped and patterned to survive B&W print."""
    m = ui._count(mechanical)
    e = ui._count(ebike)
    f = ui._count(free)
    u = ui._count(unaccounted)
    cells = (
        ['<div class="lf-dock m" title="Mechanical bike">M</div>'] * m
        + ['<div class="lf-dock e" title="Electric bike">E</div>'] * e
        + ['<div class="lf-dock f" title="Free dock"></div>'] * f
        + ['<div class="lf-dock u" title="Likely broken — not counted"><span>&times;</span></div>'] * u
    )
    free_label = "free dock" if f == 1 else "free docks"
    legend = (
        '<div class="lf-dock-legend">'
        f'<div class="lf-dleg"><i class="lf-dleg-box m">M</i><span><b>{m}</b> mechanical</span></div>'
        f'<div class="lf-dleg"><i class="lf-dleg-box e">E</i><span><b>{e}</b> electric</span></div>'
        f'<div class="lf-dleg"><i class="lf-dleg-box f"></i><span><b>{f}</b> {free_label}</span></div>'
        f'<div class="lf-dleg"><i class="lf-dleg-box u"></i><span><b>{u}</b> likely broken</span></div>'
        '</div>'
    )
    return (
        f'<div class="lf-dock-grid">{"".join(cells)}</div>'
        f'{legend}'
    )


def render_map_screen(cf: pd.DataFrame, station, is_nearest_good: bool, as_of) -> None:
    state, checked_text = checked_ago(as_of)
    local_time = f"{config.local(as_of):%H:%M}"
    st.markdown(
        '<div class="lf-top">'
        '<div class="lf-brand">'
        '<span class="lf-brand-title">Live Finder</span>'
        '<span class="lf-brand-sub">V&eacute;lib&rsquo; &middot; Paris</span>'
        '</div>'
        f'<div class="lf-pill"><i class="lf-pill-dot {state}"></i>{escape(checked_text)}</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown(map_html(cf, station), unsafe_allow_html=True)

    mech = ui._count(station["mechanical"])
    ebike = ui._count(station["ebike"])
    bikes = ui._count(station["bikes"])
    free = ui._count(station["docks_free"])
    unacc = ui._count(station["broken_estimate"])
    cap = ui._count(station["capacity"])
    is_flagged = bool(station["is_flagged"])
    dist_m = float(station["dist_m"])

    kicker = (
        "Likely broken bikes"
        if is_flagged
        else ("Nearest good station" if is_nearest_good else "Selected station")
    )
    kicker_cls = "lf-kicker warn" if is_flagged else "lf-kicker"
    notice = broken_docks_notice(unacc, cap, is_flagged)
    notice_html = (
        f'<div class="lf-notice{" flagged" if is_flagged else ""}">'
        '<i class="lf-hatch-swatch"></i>'
        f'<span>{escape(notice)}</span></div>'
        if notice
        else ""
    )

    st.markdown(
        '<div class="lf-card">'
        '<div class="lf-card-head">'
        f'<span class="{kicker_cls}">{escape(kicker)}</span>'
        f'<span class="lf-walk-badge">{escape(walk_label(dist_m))} &middot; {escape(distance_label(dist_m))}</span>'
        '</div>'
        f'<div class="lf-station-name">{escape(str(station["station_name"]))}</div>'
        '<div class="lf-counts">'
        '<div class="lf-stat">'
        f'<div class="lf-stat-num">{bikes}</div>'
        '<div class="lf-stat-label">available bikes</div>'
        f'<div class="lf-stat-sub">{mech} mechanical &middot; {ebike} electric</div>'
        '</div>'
        '<div class="lf-stat">'
        f'<div class="lf-stat-num">{free}</div>'
        '<div class="lf-stat-label">free docks</div>'
        f'<div class="lf-stat-sub">of {cap} docks</div>'
        '</div>'
        '</div>'
        f'{notice_html}'
        f'<div class="lf-checked">{escape(checked_text)} &middot; {escape(local_time)} Paris time</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    with st.container(key="lf_cta"):
        st.button("Route me there", key="lf_route_map", width="stretch")


def render_station_screen(station, as_of) -> None:
    state, checked_text = checked_ago(as_of)
    local_time = f"{config.local(as_of):%H:%M}"
    st.markdown(
        '<div class="lf-top">'
        '<span class="lf-back">&larr; Nearby</span>'
        f'<div class="lf-pill"><i class="lf-pill-dot {state}"></i>{escape(checked_text)}</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    mech = ui._count(station["mechanical"])
    ebike = ui._count(station["ebike"])
    bikes = ui._count(station["bikes"])
    free = ui._count(station["docks_free"])
    unacc = ui._count(station["broken_estimate"])
    cap = ui._count(station["capacity"])
    is_flagged = bool(station["is_flagged"])
    dist_m = float(station["dist_m"])

    notice = broken_docks_notice(unacc, cap, is_flagged)
    notice_html = (
        f'<div class="lf-notice{" flagged" if is_flagged else ""}">'
        '<i class="lf-hatch-swatch"></i>'
        f'<span>{escape(notice)}</span></div>'
        if notice
        else ""
    )

    st.markdown(
        '<div class="lf-card">'
        f'<div class="lf-station-name lg">{escape(str(station["station_name"]))}</div>'
        f'<div class="lf-meta-line">{escape(walk_label(dist_m))} &middot; '
        f'{escape(distance_label(dist_m))}</div>'
        '<div class="lf-counts">'
        '<div class="lf-stat">'
        f'<div class="lf-stat-num">{bikes}</div>'
        '<div class="lf-stat-label">available bikes</div>'
        f'<div class="lf-stat-sub">{mech} mechanical &middot; {ebike} electric</div>'
        '</div>'
        '<div class="lf-stat">'
        f'<div class="lf-stat-num">{free}</div>'
        '<div class="lf-stat-label">free docks</div>'
        f'<div class="lf-stat-sub">of {cap} docks</div>'
        '</div>'
        '</div>'
        f'{notice_html}'
        f'<div class="lf-checked">{escape(checked_text)} &middot; {escape(local_time)} Paris time</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="lf-card">'
        '<div class="lf-section-head">'
        '<span class="lf-section-title">Docks right now</span>'
        f'<span class="lf-section-sub">{cap} docks</span>'
        '</div>'
        f'{dock_grid_html(mech, ebike, free, unacc)}'
        '</div>',
        unsafe_allow_html=True,
    )

    with st.container(key="lf_cta"):
        st.button("Route me there", key="lf_route_station", width="stretch")


def render_report_screen(station, dock_number: int) -> None:
    station_name = str(station["station_name"]) if station is not None else "Paris"
    st.markdown(
        '<div class="lf-top">'
        '<div class="lf-brand">'
        '<span class="lf-brand-title">Live Finder</span>'
        '</div>'
        f'<div class="lf-pill">{escape(_short_station_label(station_name))}</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="lf-report-hero">'
        '<div class="lf-report-eyebrow">Unlock check</div>'
        f'<h1 class="lf-report-title">Bike at dock {dock_number}</h1>'
        '<p class="lf-report-sub">You just took this bike</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    chosen_chips = st.session_state.setdefault("lf_report_chips", [])

    with st.container(key="lf_broken_btn"):
        if st.button("This bike doesn't work", key="lf_report_broken", width="stretch"):
            st.session_state["lf_report_status"] = "broken"

    st.markdown(
        '<div class="lf-chips-label">What&rsquo;s wrong? <span style="color:var(--muted);font-weight:500">(optional)</span></div>',
        unsafe_allow_html=True,
    )

    with st.container(key="lf_chips"):
        for row_idx in range(0, len(REPORT_REASONS), 2):
            cols = st.columns(2)
            for col, reason in zip(cols, REPORT_REASONS[row_idx:row_idx + 2]):
                active = reason in chosen_chips
                if col.button(
                    reason,
                    key=f"lf_chip_{reason.lower().replace(' ', '_')}",
                    type="primary" if active else "secondary",
                    width="stretch",
                ):
                    if active:
                        chosen_chips.remove(reason)
                    else:
                        chosen_chips.append(reason)
                    st.rerun()

    st.markdown('<div style="height:1.1rem"></div>', unsafe_allow_html=True)

    with st.container(key="lf_fine_btn"):
        if st.button("It's fine, ride on", key="lf_report_fine", width="stretch"):
            st.session_state["lf_report_status"] = "fine"

    status = st.session_state.get("lf_report_status")
    if status == "broken":
        detail = f" ({', '.join(chosen_chips)})" if chosen_chips else ""
        st.markdown(
            f'<div class="lf-confirm fault">Reported dock {dock_number}{escape(detail)}.</div>',
            unsafe_allow_html=True,
        )
    elif status == "fine":
        st.markdown(
            '<div class="lf-confirm">Marked OK &mdash; ride safe.</div>',
            unsafe_allow_html=True,
        )


def render() -> None:
    st.markdown(LIVE_FINDER_CSS, unsafe_allow_html=True)
    if (_query_param("embed") or "").lower() == "true":
        st.markdown(EMBED_CSS, unsafe_allow_html=True)

    if CITY not in ui.snapshot_cities():
        st.error(
            "No Paris snapshots on disk. Run `python3 -m velib.poller start` "
            "from `velib-explorer/` to collect some."
        )
        return

    screen = parse_screen(_query_param("screen", "map"))
    requested_station = _query_param("station")
    dock_number = parse_dock_number(_query_param("dock"))

    cf, as_of = build_station_frame()
    if cf.empty or as_of is None:
        st.info("No Paris stations to show.")
        return

    station, is_nearest_good = pick_station(cf, requested_station)
    if screen == "map":
        render_map_screen(cf, station, is_nearest_good, as_of)
    elif screen == "station":
        render_station_screen(station, as_of)
    else:
        render_report_screen(station, dock_number)


render()
