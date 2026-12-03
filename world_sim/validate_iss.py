"""Step 7: check our pass pipeline against the real world using the ISS.

Our satellites are made up, so nothing outside can confirm their passes. The
ISS is real: load its current TLE, predict passes over your city with the
same code path the sim uses (SGP4 -> altaz -> edge detector), and compare
with a public predictor such as Heavens-Above ("All passes", not just visible
ones) or N2YO. Rise/peak/set should agree within about a minute.

    python -m world_sim.validate_iss --lat 40.71 --lon -74.01 --tz America/New_York

Without internet access to CelesTrak, save the two TLE lines to a file:
    python -m world_sim.validate_iss --tle-file iss.tle --lat ... --lon ...
"""

import argparse
from datetime import timedelta
from zoneinfo import ZoneInfo

import numpy as np
from skyfield.api import EarthSatellite, load, wgs84

from world_sim.eclipse import load_ephemeris
from world_sim.gateways import Gateway
from world_sim.visibility import find_passes

CELESTRAK_ISS = "https://celestrak.org/NORAD/elements/gp.php?CATNR=25544&FORMAT=tle"
MIN_ELEVATION_DEG = 10.0  # what pass predictors usually list
COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
           "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def compass(az_deg: float) -> str:
    return COMPASS[int((az_deg + 11.25) % 360 // 22.5)]


def load_iss(tle_file: str | None, ts) -> EarthSatellite:
    if tle_file:
        lines = [ln.rstrip() for ln in open(tle_file) if ln.strip()]
        l1, l2 = [ln for ln in lines if ln.startswith("1 ")][0], [ln for ln in lines if ln.startswith("2 ")][0]
        return EarthSatellite(l1, l2, "ISS", ts)
    return load.tle_file(CELESTRAK_ISS, reload=True)[0]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lat", type=float, required=True)
    p.add_argument("--lon", type=float, required=True)
    p.add_argument("--tz", default="UTC", help="IANA time zone for printed times, e.g. America/New_York")
    p.add_argument("--days", type=float, default=3)
    p.add_argument("--tle-file")
    p.add_argument("--start", help="UTC start 'YYYY-MM-DD HH:MM' (default: now)")
    args = p.parse_args()

    ts = load.timescale()
    iss = load_iss(args.tle_file, ts)
    tz = ZoneInfo(args.tz)
    t0 = ts.now() if not args.start else ts.utc(*map(int, args.start.replace("-", " ").replace(":", " ").split()))
    age_days = t0 - iss.epoch
    print(f"{iss.name}  TLE epoch {iss.epoch.utc_strftime('%Y-%m-%d %H:%M')} UTC "
          f"(age at start: {abs(age_days):.1f} days; past ~3 days predictions drift by minutes)")
    if abs(age_days) > 3:
        print("  WARNING: stale TLE, expect timing differences against live predictors")

    here = Gateway("you", args.lat, args.lon)
    times = ts.tt_jd(t0.tt + np.arange(0, args.days * 86400, 10) / 86400)
    passes = find_passes("ISS", iss, here, times, MIN_ELEVATION_DEG)

    # Independent check: Skyfield's own root-finding pass search.
    ev_t, ev = iss.find_events(here.location, times[0], times[-1], altitude_degrees=MIN_ELEVATION_DEG)
    rises = [t for t, e in zip(ev_t, ev) if e == 0]

    eph = load_ephemeris()
    sun, earth = eph["sun"], eph["earth"]
    observer = earth + here.location

    print(f"\nPasses above {MIN_ELEVATION_DEG:.0f} deg at ({args.lat:+.2f}, {args.lon:+.2f}), "
          f"next {args.days:g} days, times in {args.tz}\n")
    print("  date        rise      peak (elev)       set      dur    rise->set dir   visible?  find_events rise")
    for ps in passes:
        if ps.truncated:
            continue
        sub = ts.tt_jd(np.linspace(ps.start.tt, ps.end.tt, 60))
        alt, az, _ = (iss - here.location).at(sub).altaz()
        k = int(np.argmax(alt.degrees))
        sunlit = iss.at(sub[k]).is_sunlit(eph)
        sun_alt = observer.at(sub[k]).observe(sun).apparent().altaz()[0].degrees
        visible = "yes" if (sunlit and sun_alt < -6) else "no"
        match = min(rises, key=lambda r: abs(r - ps.start), default=None)
        diff = "" if match is None else f"{(match - ps.start) * 86400:+5.0f} s"
        loc = lambda t: t.utc_datetime().astimezone(tz)  # noqa: E731
        print(f"  {loc(ps.start):%a %b %d}  {loc(ps.start):%H:%M:%S}  {loc(sub[k]):%H:%M:%S} ({alt.degrees[k]:4.1f})  "
              f"{loc(ps.end):%H:%M:%S}  {ps.duration_min:4.1f}m  "
              f"{compass(az.degrees[0]):>3} -> {compass(az.degrees[-1]):<3}      {visible:3}      {diff}")
    print("\nCompare rise/peak/set with https://www.heavens-above.com (choose 'All passes') "
          "or https://www.n2yo.com/passes/?s=25544. Our step is 10 s, so expect up to ~10 s here "
          "and up to a minute against sites that round or use a slightly different TLE.")


if __name__ == "__main__":
    main()
