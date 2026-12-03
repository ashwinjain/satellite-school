# Satellite School

A hardware-in-the-loop testbed for a scaled-down, Starlink-inspired LEO broadband constellation: three satellites, two ground gateways and simulated inter-satellite links. The flight software is written from scratch to learn satellite bus flight software end to end.

**Status:** Phase 0, mission design and requirements.

- [Concept of operations](docs/conops.md)
- [Software requirements](docs/requirements.md)
- [Skyfield guide](docs/skyfield-guide.md)

## Running the world sim

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m world_sim.demo_orbits
python -m world_sim.demo_passes
python -m world_sim.demo_eclipse
python -m world_sim.plots                 # writes docs/img/*.png
python -m world_sim.run_sim --speed 60    # live truth over UDP; watch with: python -m world_sim.listen_state
python -m world_sim.validate_iss --lat 40.71 --lon -74.01 --tz America/New_York
```

![Ground tracks](docs/img/ground_tracks.png)
![Passes over 24 h](docs/img/passes_timeline.png)
![Eclipse length across 2027](docs/img/eclipse_year.png)
