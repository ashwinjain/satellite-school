"""When each satellite is in Earth's shadow, and why that changes over the year.

Two ideas:
- Eclipse: the satellite is in Earth's shadow, so the solar panels make no
  power and the battery carries the load. Skyfield's is_sunlit() answers
  "is Earth blocking the Sun?" for every time in an array.
- Beta angle: the angle between the Sun's direction and the orbit plane.
  Near 0 deg the Sun is edge-on to the orbit ring and the satellite crosses
  the shadow every lap (longest eclipse). Above about 67 deg at 550 km the
  ring clears the shadow entirely (no eclipse). The beta angle drifts because
  RAAN drifts (~4.5 deg/day west) and the Sun moves (~1 deg/day).
"""

from dataclasses import dataclass
from math import acos, asin, cos, degrees, radians, sqrt

import warnings

import numpy as np
from skyfield.api import EarthSatellite, Loader
from skyfield.timelib import Time
# skyfield-data warns that its bundled Earth-orientation table is out of
# date. We only use its de421 Sun/planet file, which runs to 2050.
warnings.filterwarnings("ignore", message="The file finals2000A.all has expired")
from skyfield_data import get_skyfield_data_path  # noqa: E402

EARTH_RADIUS_KM = 6378.137  # WGS84 equatorial radius


def load_ephemeris():
    """JPL's table of Sun/Moon/planet positions (de421: 1900-2050).

    skyfield-data ships a copy, so this works without downloading from JPL.
    """
    return Loader(get_skyfield_data_path())("de421.bsp")


def sunlit(sat: EarthSatellite, times: Time, eph) -> np.ndarray:
    """True where the satellite is in sunlight, False where it's in shadow."""
    return sat.at(times).is_sunlit(eph)


@dataclass
class Eclipse:
    satellite: str
    start: Time  # shadow entry
    end: Time    # shadow exit
    truncated: bool = False  # cut off by the start or end of the time window

    @property
    def duration_min(self) -> float:
        return (self.end - self.start) * 24 * 60


def find_eclipses(sat_name: str, sat: EarthSatellite, times: Time, eph) -> list[Eclipse]:
    """Same edge detector as visibility.find_passes(), on 'in shadow' instead of 'visible'."""
    dark = ~sunlit(sat, times, eph)
    eclipses: list[Eclipse] = []
    start_i = None
    for i, d in enumerate(dark):
        if d and start_i is None:
            start_i = i
        elif not d and start_i is not None:
            eclipses.append(Eclipse(sat_name, times[start_i], times[i - 1], truncated=start_i == 0))
            start_i = None
    if start_i is not None:
        eclipses.append(Eclipse(sat_name, times[start_i], times[-1], truncated=True))
    return eclipses


def beta_angle_deg(sat: EarthSatellite, times: Time, eph) -> np.ndarray:
    """Angle between the Sun direction and the orbit plane, in degrees.

    The orbit plane's "normal" (the axis the ring spins around) is r x v.
    beta = 90 deg minus the angle between that axis and the Sun, which is
    asin(normal . sun) for unit vectors.
    """
    g = sat.at(times)
    r, v = g.position.km, g.velocity.km_per_s
    normal = np.cross(r, v, axis=0)
    normal /= np.linalg.norm(normal, axis=0)
    sun = (eph["sun"] - eph["earth"]).at(times).position.km
    sun /= np.linalg.norm(sun, axis=0)
    return np.degrees(np.arcsin(np.sum(normal * sun, axis=0)))


def predicted_eclipse_min(beta_deg: float, altitude_km: float, period_min: float) -> float:
    """Textbook eclipse length for a circular orbit (cylindrical shadow).

    Used as an independent check on the Skyfield result. No eclipse once
    |beta| exceeds beta* = asin(Re / (Re + h)).
    """
    r = EARTH_RADIUS_KM + altitude_km
    beta_star = asin(EARTH_RADIUS_KM / r)
    if abs(radians(beta_deg)) >= beta_star:
        return 0.0
    fraction = degrees(acos(sqrt(altitude_km**2 + 2 * EARTH_RADIUS_KM * altitude_km)
                            / (r * cos(radians(beta_deg))))) / 180.0
    return fraction * period_min


def no_eclipse_beta_deg(altitude_km: float) -> float:
    """Beta angle above which there is no eclipse at all."""
    return degrees(asin(EARTH_RADIUS_KM / (EARTH_RADIUS_KM + altitude_km)))
