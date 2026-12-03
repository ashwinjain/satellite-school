"""One snapshot of the simulated universe at one instant.

This is "truth": the link emulator and the simulated sensors will read these
snapshots. Mission control and the flight software never do; they work from
their own predictions (see conops.md, "truth vs knowledge").
"""

from itertools import combinations

from world_sim.eclipse import load_ephemeris
from world_sim.gateways import GATEWAYS, MIN_ELEVATION_DEG
from world_sim.geometry import has_line_of_sight
from world_sim.timebase import from_gps_seconds, utc_label
from skyfield.api import wgs84


class World:
    """Holds everything that doesn't change between ticks (satellites, Sun table)."""

    def __init__(self, sats):
        self.sats = sats
        self.eph = load_ephemeris()

    def snapshot(self, gps_s: float) -> dict:
        """Truth at GPS second gps_s, as a plain dict (ready for JSON)."""
        t = from_gps_seconds(gps_s)
        sats, positions = {}, {}
        for name, sat in self.sats.items():
            g = sat.at(t)
            lat, lon = wgs84.latlon_of(g)
            positions[name] = g.position.km
            visible = []
            for gw in GATEWAYS:
                alt, _az, dist = (sat - gw.location).at(t).altaz()
                if alt.degrees >= MIN_ELEVATION_DEG:
                    visible.append({"gateway": gw.name,
                                    "elevation_deg": round(float(alt.degrees), 2),
                                    "range_km": round(float(dist.km), 1)})
            sats[name] = {
                "position_gcrs_km": [round(float(x), 3) for x in g.position.km],
                "velocity_gcrs_km_s": [round(float(x), 5) for x in g.velocity.km_per_s],
                "lat_deg": round(float(lat.degrees), 4),
                "lon_deg": round(float(lon.degrees), 4),
                "altitude_km": round(float(wgs84.height_of(g).km), 3),
                "sunlit": bool(g.is_sunlit(self.eph)),
                "gateways_in_view": visible,
            }
        isl = {f"{a}<->{b}": bool(has_line_of_sight(positions[a], positions[b]))
               for a, b in combinations(self.sats, 2)}
        return {"gps_s": gps_s, "utc": utc_label(t), "satellites": sats, "isl_line_of_sight": isl}
