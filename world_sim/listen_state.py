"""Print the truth snapshots that run_sim.py publishes. A stand-in for the
link emulator / sensor sim, to show that any program can listen.

    python -m world_sim.listen_state [--port 47000]
"""

import argparse
import json
import socket

from world_sim.run_sim import DEFAULT_PORT


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = p.parse_args()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", args.port))
    print(f"Listening on udp://127.0.0.1:{args.port}")
    while True:
        snap = json.loads(sock.recv(65535))
        hero = snap["satellites"]["hero"]
        print(f"{snap['utc']}  hero lat {hero['lat_deg']:+7.2f} lon {hero['lon_deg']:+8.2f} "
              f"alt {hero['altitude_km']:6.1f} km  {'sunlit' if hero['sunlit'] else 'ECLIPSE'}  "
              f"gateways {[g['gateway'] for g in hero['gateways_in_view']]}  "
              f"ISL {snap['isl_line_of_sight']}")


if __name__ == "__main__":
    main()
