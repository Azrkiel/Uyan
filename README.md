# Uyan

Uyan is the test bench for what [Mirum](https://github.com/Azrkiel/Mirum) designs: engines, cars and aircraft, simulated before anybody builds them. Give it a design that Mirum saved and it says what the design does, which limits it keeps, and how far off those answers can be.

Every result is a prediction, not a measurement, and nothing that passes here is certified for anything.

## Install

With [uv](https://docs.astral.sh/uv/) on Windows, macOS or Linux:

```bash
uv tool install --python 3.12 https://github.com/Azrkiel/Uyan/archive/refs/heads/main.zip
```

## Use

```bash
uyan list                         # what there is to test
uyan example beam my-beam.json    # a design to start from
uyan test my-beam.json            # test it: a file, or the folder that Mirum saved it in
uyan test a.json b.json --json    # the same for another program
uyan compare                      # the simulators beside what was measured or published
```

`uyan test` finds out by itself what kind of design it was given. It ends with 0 when every check passed, 1 when one did not, and 2 when the design could not be tested. What it found goes into a new folder in `uyan-results`.

## What it tests

| Test | What it finds out |
|---|---|
| [`engine`](docs/engines/engine.md) | What a car engine gives, weighs and burns, how long it lasts, and whether it stands its pressure, heat, oil film, twisting and ringing |
| [`car`](docs/cars/car.md) | How fast a whole car is, round a track and in a straight line, what it weighs, and whether its tub, crash tubes, wishbones, panels, brakes, cooling and wiring stand that |
| [`co2-car`](docs/co2-cars.md) | How fast a CO2 dragster goes down its 20 m, how sure that is, and whether it keeps to the rules of its season |
| [`glider`](docs/gliders.md) | How far a small glider glides, how to balance it and set its tail, and whether it rights itself |
| [`glider-build`](docs/aircraft.md) | How far a glider gets once its parts are made and weighed, how sure that is, and whether its spar stands the launch |
| [`layout`](docs/aircraft.md) | Whether a swept wing without a tail, a small wing in front or two wings in a row balance, and what their controls do |
| [`aircraft`](docs/aircraft.md) | How an aircraft moves after a push, and whether that dies out |
| [`body`](docs/air.md) | How much air drags on a smooth body near a moving track, and presses it down |
| [`airfoil`](docs/air.md) | How much an aerofoil lifts and drags at every angle, and where the air lets go of it, with XFOIL |
| [`wing`](docs/air.md) | Whether a wing holds its weight, what that costs, and whether its spar stands the strongest gust and turn |
| `beam` | How far a cantilever bends under a force at its end, and its stress at the clamp |
| `plate` | How far a flat plate bends under pressure, and its greatest stress |
| [`circuit`](docs/circuits.md) | The voltages, currents and power in a circuit from KiCad or a SPICE deck, at rest, over time and over frequency |
| `hot-bar` | How hot a bar gets that is heated at one end, how much it grows, and whether its gap closes |

## Where it comes from

The simulations were written for Mirum and are copied from it. [`tools/from_mirum.json`](tools/from_mirum.json) names the commit, every copied file and every change to one. On each pull request the checks

- copy every file again and fail if one here differs (`tools/from_mirum.py --check`);
- run the same designs through Mirum's own code and through Uyan's, and compare all numbers to the last bit (`tools/same_numbers.py`).

To bring over what changed in Mirum, put its new commit into `from_mirum.json` and run `python tools/from_mirum.py PATH-TO-MIRUM`. A file that should go its own way here is taken off the list first.

## Work on it

```bash
uv venv --python 3.12 && uv pip install -e ".[test]"
uv run --no-sync python -m pytest
```

A new test is a module in `src/uyan/benches` with a list `BENCHES`; `src/uyan/bench.py` says what a bench is.

MIT licence, as Mirum. See `LICENSE`.
