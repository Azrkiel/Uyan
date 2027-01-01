# Test an engine

```bash
uyan test my-folder                        # the folder in which Mirum saved an engine, or its engine.json
uyan test my-folder --tune my-tune.json    # the same engine with your maps for the control unit
uyan test my-folder --duty race            # on another day's work
uyan compare engine                        # the simulator beside thirteen real engines
```

An engine is one file, `engine.json`: its layout (how many cylinders, in which rows, round which shaft), some twenty numbers such as bore, stroke and valve times, its fuel, and what it was asked for. Change a number and test again. `examples/engines/evolved` is one that Mirum grew. The test takes about a minute.

## What is tested

| What | How | More |
|---|---|---|
| Power, torque, fuel | A whole cycle in small steps, with pressure waves in every pipe and a flame that grows in the real chamber | [airflow.md](airflow.md) |
| Knock | The last gas may not light itself | |
| Heat | How hot piston, head and liner get, by finite volumes | [heat.md](heat.md) |
| What the heat bends | The piston's hot shape, the room that it needs, and whether the head stays bent | [bending.md](bending.md) |
| The crankshaft | Its fillets for ever, its own twisting at every speed, with a damper where it needs one, and with a dead cylinder | [vibration.md](vibration.md) |
| Parts that ring | Valve springs, rods, crowns, the shaft between two bearings | [vibration.md](vibration.md) |
| The oil film | How thin it gets in every bearing from idling to 5 % over the highest speed | [oil.md](oil.md) |
| Life | Hours to a rebuild, part by part, on a stated day's work | [life.md](life.md) |
| Fuel and spark | Whether the fuel reaches every injector and every spark comes in time, and the coil in the circuit engine | [the circuit test](../circuits.md) |
| The car around it | Room, gearbox, mounts, cooling, air, exhaust, electrics, balance | |

## What you get

| File | What it is |
|---|---|
| `engine.html` | The engine running, slowed down, with sliders for spark and fuel. Works offline |
| `scorecard.md`, `report.json` | Every number, check and weight, to read and for another program |
| `engine.json`, `tune.json` | The engine and its maps, to change and test again |
| `curve.csv`, `fuel-line.csv`, `car.csv` | Power and torque, every part from the tank to the injectors, every link to the car |
| `twist.csv`, `oil.csv`, `piston-shape.csv` | The crankshaft's twist and the oil film at every speed, and the hot piston's shape |
| `ignition.cir` | The ignition circuit, which `uyan test` takes too |

## How sure it is

Not very, and it says how much. Real engines gave 0.78 to 1.09 times the power that this model predicts, and [checked.md](checked.md) lists them. The likely number comes first everywhere, the prediction after it. How long an engine lasts is less sure than its power: [life.md](life.md).

Not simulated: the flow inside the cylinder in 3D (two equations stand for it), how block, heads and valve gear shake, how the heat bends block, bores and valves, wear of valve gear and turbochargers, sealing, hot spots in the cooling jacket, exhaust clean-up, noise, casting and cost. No engine from here is ready to build.

What was read for it: [sources.md](sources.md). The simulator was written for Mirum, which also grows engines and draws their parts.
