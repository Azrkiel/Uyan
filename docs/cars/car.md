# Test a whole car

```bash
uyan test my-car                                   # the folder in which Mirum saved a car, or its car.json
uyan test my-car --engine my-engine/engine.json    # the same car around another engine
uyan test my-car --air                             # and solve its air in 3D, where OpenFOAM is installed
uyan compare car                                   # the simulator beside eight real cars
```

A car is one file, `car.json`: a plan, some 70 numbers, and the numbers of its engine. Change one and test again. `examples/cars/plain` is a car to try this with: a W15 and every other number in the middle between its limits. Nobody designed it, and it breaks many limits. The test takes about half a minute.

## How a car is described

- **A plan**: its engine; behind the seats, in front of them, behind the rear axle, one at each end, or two side by side; seats side by side, staggered or in line; rear or all wheels driven; with or without fans that suck the car to the road; petrol or hybrid, with motors at the front wheels, at the gearbox or both.
- **Choices**: `tyres` (`car`, `slick`, `both`, `record`, or `wish` for a tyre that nobody makes), `carbon` for what is still of metal and need not be, `straight` for open exhaust pipes.
- **Some 70 numbers**, nearly all of them extras over what people, engine, wheels and crash need. So a random car is odd, but it is a car. `src/uyan/cars/car.py` has each of them with its limits and what it means.

## What is tested

| What | How | More |
|---|---|---|
| Air | Learned from 103 solutions in 3D of other cars, always the worse end of what it holds for likely. With `--air` OpenFOAM on the car itself, with a moving road and turning wheels | [checked.md](checked.md) |
| Driving | Every gear and shift, tyres that lose grip with load and speed, weight that moves, a whole lap, 0 to 400 km/h and back | [checked.md](checked.md) |
| Top speed | What sets it, and its likely range with power, drag and losses as uncertain as they are | |
| Tub | Finite elements: how stiff it is in twist, and what a pothole does to it | |
| Crash | Head on into a wall and hit from behind, in steps of 0.02 ms, with weak, likely and strong carbon, and what the belts do to the people | [crash.md](crash.md) |
| Body in the wind | Every panel under the strongest suction that its place can see, the wing as a beam, the bent floor | [wind.md](wind.md) |
| Wishbones | Every rod in 3D, in six load cases, and how the wheel moves | |
| Brakes, cooling, tank, electrics | What each has to bear at top speed and on the track | |
| Wiring | The whole 12 V net in the circuit engine, with every relay's coil | [the circuit test](../circuits.md) |
| Does it all fit? | Every part has a box that has to lie inside the skin | |
| Hybrids | Motors, battery and a generator on the exhaust: what they give and weigh, how warm the cells get, and whether every lap can be repeated | [sources.md](sources.md) |

## What you get

`scorecard.md` and `report.json` with every number, check and weight; `car.json` to change and test again; `weights.csv`, `suspension.csv`, `lap.csv`, `crash.csv`, `panels.csv`; `wiring.csv`, and `wiring.cir`, which `uyan test` takes too.

## How sure it is

Real cars came out within 6 % in top speed and 3 to 7 % in laps, and the simulator is too kind to some above 300 km/h: [checked.md](checked.md) has every number.

A prediction is not a measurement, and no car from here is ready to build. Nobody has tested a tyre at these speeds with this car on it, crashed it, or driven it. Seats, dash, pumps, lamps and control units are stand-ins with a sensible size and weight. `scorecard.md` says for each part whether it was designed, sized by a rule or stands in, and what was not simulated.

Mirum also grows cars and draws every part as a solid. Whether two drawn parts touch is checked there, not here. What was read for all this: [sources.md](sources.md).
