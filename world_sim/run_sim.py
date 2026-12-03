"""Step 5: run the world sim as a clock and publish truth every simulated second.

Each tick: advance the sim clock 1 s (GPS time), compute a snapshot, send it
as one JSON datagram over UDP. Anything on the machine (later: the link
emulator, the simulated sensors) can listen without the sim knowing about it.

    python -m world_sim.run_sim                     # real time, forever
    python -m world_sim.run_sim --speed 60          # 1 sim minute per real second
    python -m world_sim.run_sim --speed 0 --duration 600   # as fast as possible

Watch it from another terminal:
    python -m world_sim.listen_state
"""

import argparse
import json
import socket
import time

from world_sim.constellation import EPOCH_GPS_S, build_constellation
from world_sim.state import World

DEFAULT_PORT = 47000
TICK_S = 1  # simulated seconds per tick


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--speed", type=float, default=1.0,
                   help="simulated seconds per real second (0 = as fast as possible)")
    p.add_argument("--duration", type=float, default=None, help="simulated seconds to run (default: forever)")
    p.add_argument("--start", type=float, default=EPOCH_GPS_S, help="start time, GPS seconds")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--print-every", type=int, default=60, help="print a status line every N sim seconds")
    return p.parse_args()


def status_line(snap: dict) -> str:
    parts = []
    for name, s in snap["satellites"].items():
        gws = ",".join(g["gateway"] for g in s["gateways_in_view"]) or "-"
        parts.append(f"{name}: {'sun ' if s['sunlit'] else 'DARK'} gw={gws}")
    return f"{snap['utc']}  " + "  |  ".join(parts)


def main() -> None:
    args = parse_args()
    world = World(build_constellation())
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    gps_s = args.start
    end = None if args.duration is None else args.start + args.duration
    wall_start = time.monotonic()
    ticks = 0
    rate = f"{args.speed:g}x real time" if args.speed > 0 else "max speed"
    print(f"Publishing truth to udp://{args.host}:{args.port} at {rate}. Ctrl-C to stop.")
    try:
        while end is None or gps_s <= end:
            snap = world.snapshot(gps_s)
            sock.sendto(json.dumps(snap).encode(), (args.host, args.port))
            if ticks % args.print_every == 0:
                print(status_line(snap))
            ticks += 1
            gps_s += TICK_S
            if args.speed > 0:
                # Sleep until the wall clock catches up with the sim clock, so
                # small per-tick compute times don't add up into drift.
                due = wall_start + ticks * TICK_S / args.speed
                time.sleep(max(0.0, due - time.monotonic()))
    except KeyboardInterrupt:
        pass
    wall = time.monotonic() - wall_start
    print(f"\n{ticks} ticks in {wall:.1f} s wall time ({ticks * TICK_S / wall:.0f}x real time)")


if __name__ == "__main__":
    main()
