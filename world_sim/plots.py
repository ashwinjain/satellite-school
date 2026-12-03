"""Step 6: save the world sim's key results as pictures in docs/img/.

    python -m world_sim.plots

- ground_tracks.png: 3 orbits of ground track for each satellite, plus each
  gateway's 25-degree "can talk" circle.
- passes_timeline.png: 24 h of passes per gateway (which satellite, when).
- eclipse_year.png: hero's eclipse length per orbit across 2027.
"""

from datetime import date, timedelta
from math import acos, asin, cos, degrees, radians
from pathlib import Path

import matplotlib
import matplotlib.dates

matplotlib.use("Agg")  # write files, no window
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from skyfield.api import wgs84  # noqa: E402

from world_sim.constellation import CONSTELLATION, EPOCH_GPS_S, build_constellation, period_minutes  # noqa: E402
from world_sim.eclipse import EARTH_RADIUS_KM, load_ephemeris, no_eclipse_beta_deg  # noqa: E402
from world_sim.gateways import GATEWAYS, MIN_ELEVATION_DEG  # noqa: E402
from world_sim.timebase import from_gps_seconds  # noqa: E402
from world_sim.visibility import find_passes  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs" / "img"
COLORS = {"hero": "#257de0", "lite-1": "#f47230", "lite-2": "#00b894"}  # fixed per satellite
INK, MUTED, GRID = "#1f2328", "#59636e", "#e3e6ea"
ALTITUDE_KM = CONSTELLATION[0].altitude_km


def style(ax):
    ax.set_facecolor("white")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def coverage_radius_deg(altitude_km: float, min_elev_deg: float) -> float:
    """Earth-centre angle from a gateway to the edge of its visibility circle."""
    e = radians(min_elev_deg)
    nadir = asin(EARTH_RADIUS_KM * cos(e) / (EARTH_RADIUS_KM + altitude_km))
    return 90.0 - min_elev_deg - degrees(nadir)


def circle_latlon(lat0, lon0, radius_deg, n=180):
    """Points at a fixed great-circle distance from (lat0, lon0)."""
    la0, lo0, r = radians(lat0), radians(lon0), radians(radius_deg)
    b = np.linspace(0, 2 * np.pi, n)
    lat = np.arcsin(np.sin(la0) * np.cos(r) + np.cos(la0) * np.sin(r) * np.cos(b))
    lon = lo0 + np.arctan2(np.sin(b) * np.sin(r) * np.cos(la0), np.cos(r) - np.sin(la0) * np.sin(lat))
    return np.degrees(lat), (np.degrees(lon) + 180) % 360 - 180


def split_at_dateline(lon, lat):
    """Break a track where it wraps from +180 to -180 so no line crosses the map."""
    jumps = np.where(np.abs(np.diff(lon)) > 180)[0] + 1
    return zip(np.split(lon, jumps), np.split(lat, jumps))


def ground_tracks(sats):
    minutes = 3 * period_minutes(ALTITUDE_KM)
    times = from_gps_seconds(EPOCH_GPS_S + np.arange(0, minutes * 60, 20))
    fig, ax = plt.subplots(figsize=(11, 5.6), dpi=150)
    style(ax)
    r = coverage_radius_deg(ALTITUDE_KM, MIN_ELEVATION_DEG)
    for gw in GATEWAYS:
        lat, lon = circle_latlon(gw.lat_deg, gw.lon_deg, r)
        for lo, la in split_at_dateline(lon, lat):
            ax.fill(lo, la, color=MUTED, alpha=0.10, linewidth=0) if len(lo) > 2 else None
            ax.plot(lo, la, color=MUTED, linewidth=1, linestyle=(0, (3, 3)))
        ax.plot(gw.lon_deg, gw.lat_deg, marker="s", markersize=6, color=INK)
        ax.annotate(gw.name, (gw.lon_deg, gw.lat_deg), xytext=(6, -12), textcoords="offset points",
                    fontsize=9, color=INK)
    for name, sat in sats.items():
        lat, lon = wgs84.latlon_of(sat.at(times))
        for i, (lo, la) in enumerate(split_at_dateline(lon.degrees, lat.degrees)):
            ax.plot(lo, la, color=COLORS[name], linewidth=2, label=name if i == 0 else None)
        ax.plot(lon.degrees[0], lat.degrees[0], "o", markersize=8, color=COLORS[name],
                markeredgecolor="white", markeredgewidth=2)
    ax.set_xlim(-180, 180)
    ax.set_ylim(-70, 70)
    ax.set_xticks(range(-180, 181, 60))
    ax.set_yticks(range(-60, 61, 30))
    ax.set_xlabel("Longitude (deg)", color=MUTED, fontsize=9)
    ax.set_ylabel("Latitude (deg)", color=MUTED, fontsize=9)
    ax.set_title("Ground tracks, first 3 orbits from 2027-01-01 00:00 UTC (dot = start). "
                 f"Shaded: where each gateway sees a satellite above {MIN_ELEVATION_DEG:.0f} deg",
                 fontsize=10, color=INK, loc="left")
    ax.legend(loc="lower left", frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "ground_tracks.png")
    plt.close(fig)


def passes_timeline(sats):
    times = from_gps_seconds(EPOCH_GPS_S + np.arange(0, 24 * 3600 + 1, 30))
    fig, ax = plt.subplots(figsize=(11, 3.6), dpi=150)
    style(ax)
    ax.grid(axis="y", visible=False)
    lane = 0.22
    for row, gw in enumerate(GATEWAYS):
        for k, (name, sat) in enumerate(sats.items()):
            for p in find_passes(name, sat, gw, times):
                start_h = (p.start - times[0]) * 24
                dur_h = max(p.duration_min / 60, 0.02)
                ax.broken_barh([(start_h, dur_h)], (row + (k - 1) * lane - lane / 2, lane * 0.9),
                               color=COLORS[name])
    for name in sats:
        ax.plot([], [], color=COLORS[name], linewidth=6, label=name)
    ax.set_yticks(range(len(GATEWAYS)), [g.name for g in GATEWAYS])
    ax.invert_yaxis()
    ax.set_xlim(0, 24)
    ax.set_xticks(range(0, 25, 2))
    ax.set_xlabel("Hours after 2027-01-01 00:00 UTC", color=MUTED, fontsize=9)
    ax.set_title("Passes above 25 deg over 24 h: contact comes in short bursts with 14-17 h gaps",
                 fontsize=10, color=INK, loc="left")
    ax.legend(loc="upper right", frameon=False, fontsize=9, ncol=3, bbox_to_anchor=(1, 1.18))
    fig.tight_layout()
    fig.savefig(OUT / "passes_timeline.png")
    plt.close(fig)


def eclipse_year(sats, eph):
    hero = sats["hero"]
    period = period_minutes(ALTITUDE_KM)
    orbit_s = np.arange(0, period * 60, 10)
    days = np.arange(365)
    dark = np.array([(~hero.at(from_gps_seconds(EPOCH_GPS_S + d * 86400 + orbit_s)).is_sunlit(eph)).sum()
                     * 10 / 60 for d in days])
    dates = [date(2027, 1, 1) + timedelta(days=int(d)) for d in days]
    fig, ax = plt.subplots(figsize=(11, 3.6), dpi=150)
    style(ax)
    ax.fill_between(dates, dark, color=COLORS["hero"], alpha=0.15, linewidth=0)
    ax.plot(dates, dark, color=COLORS["hero"], linewidth=2)
    for d, v in zip(dates, dark):
        if v == 0:
            ax.axvspan(d, d + timedelta(days=1), color="#f2a600", alpha=0.25, linewidth=0)
    i = int(np.argmax(dark))
    ax.annotate(f"max {dark[i]:.1f} min", (dates[i], dark[i]), xytext=(0, 8), textcoords="offset points",
                ha="center", fontsize=9, color=INK)
    ax.set_ylim(0, 42)
    ax.set_ylabel("Minutes in shadow per orbit", color=MUTED, fontsize=9)
    ax.set_title(f"Hero's eclipse length across 2027. Yellow bands: no eclipse "
                 f"(|beta| > {no_eclipse_beta_deg(ALTITUDE_KM):.0f} deg)", fontsize=10, color=INK, loc="left")
    ax.xaxis.set_major_locator(matplotlib.dates.MonthLocator())
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
    ax.set_xlim(dates[0], dates[-1] + timedelta(days=1))
    fig.tight_layout()
    fig.savefig(OUT / "eclipse_year.png")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sats = build_constellation()
    ground_tracks(sats)
    passes_timeline(sats)
    eclipse_year(sats, load_ephemeris())
    for f in sorted(OUT.glob("*.png")):
        print(f"wrote {f.relative_to(OUT.parent.parent)}")


if __name__ == "__main__":
    main()
