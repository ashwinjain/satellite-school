"""Step 4: eclipses over one day, then beta angle and eclipse length over a year.

Run from the repo root:
    python -m world_sim.demo_eclipse
"""

from datetime import date, timedelta

import numpy as np

from world_sim.constellation import (CONSTELLATION, EPOCH, EPOCH_GPS_S,
                                     build_constellation, period_minutes)
from world_sim.eclipse import (beta_angle_deg, find_eclipses, load_ephemeris,
                               no_eclipse_beta_deg, predicted_eclipse_min)
from world_sim.timebase import from_gps_seconds

STEP_S = 10
DAYS_IN_YEAR = 365


def day_label(day: int) -> str:
    return (date(2027, 1, 1) + timedelta(days=int(day))).strftime('%b %d')


def one_day(sats, eph) -> None:
    gps_s = EPOCH_GPS_S + np.arange(0, 86400 + 1, STEP_S)
    times = from_gps_seconds(gps_s)
    print(f"Eclipses over 24 h from {EPOCH.utc_strftime('%Y-%m-%d %H:%M')} UTC "
          f"(GPS second {EPOCH_GPS_S}), {STEP_S} s steps\n")
    for name, sat in sats.items():
        ecl = [e for e in find_eclipses(name, sat, times, eph) if not e.truncated]
        durs = [e.duration_min for e in ecl]
        print(f"  {name:7} {len(ecl)} eclipses, {min(durs):.1f}-{max(durs):.1f} min each; "
              f"first {ecl[0].start.utc_strftime('%H:%M:%S')} - {ecl[0].end.utc_strftime('%H:%M:%S')}")
    print()


def one_year(name, sat, eph, altitude_km, period_min) -> None:
    """Sample one orbit at the start of every day; measure shadow time and beta."""
    orbit_s = np.arange(0, period_min * 60, STEP_S)
    rows = []
    for day in range(DAYS_IN_YEAR):
        times = from_gps_seconds(EPOCH_GPS_S + day * 86400 + orbit_s)
        dark_min = (~sat.at(times).is_sunlit(eph)).sum() * STEP_S / 60
        beta = float(beta_angle_deg(sat, times[:1], eph)[0])
        rows.append((day, beta, dark_min, predicted_eclipse_min(beta, altitude_km, period_min)))
    rows = np.array(rows)

    print(f"{name} over {DAYS_IN_YEAR} days (one orbit sampled per day)\n")
    print("  day  date      beta   eclipse  textbook")
    for day, beta, dark, pred in rows[::15]:
        print(f"  {int(day):3}  {day_label(day)}  {beta:+6.1f}  {dark:5.1f} m  {pred:5.1f} m")

    zero = rows[rows[:, 2] == 0][:, 0].astype(int)
    windows, start = [], None
    for i, d in enumerate(zero):
        if start is None:
            start = d
        if i == len(zero) - 1 or zero[i + 1] != d + 1:
            windows.append((start, d))
            start = None

    err = np.abs(rows[:, 2] - rows[:, 3])
    worst = int(np.argmax(err))
    print(f"\n  beta range           {rows[:, 1].min():+.1f} to {rows[:, 1].max():+.1f} deg")
    print(f"  eclipse range        {rows[:, 2].min():.1f} to {rows[:, 2].max():.1f} min per orbit")
    print(f"  no eclipse above     |beta| {no_eclipse_beta_deg(altitude_km):.1f} deg")
    print(f"  no-eclipse windows   " + ", ".join(
        f"{day_label(a)}-{day_label(b)} ({b-a+1} d)"
        for a, b in windows))
    print(f"  Skyfield vs textbook median diff {np.median(err):.2f} min, worst {err.max():.1f} min "
          f"on day {worst} (beta {rows[worst, 1]:+.1f} deg, near the no-eclipse edge)")


def main() -> None:
    eph = load_ephemeris()
    sats = build_constellation()
    one_day(sats, eph)
    hero = CONSTELLATION[0]
    one_year(hero.name, sats[hero.name], eph, hero.altitude_km, period_minutes(hero.altitude_km))


if __name__ == "__main__":
    main()
