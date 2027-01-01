# Test a small glider

```bash
uyan test my-glider               # the folder in which Mirum saved one, its design.json, or a glider.json from here
uyan example glider my-glider.json
```

It balances the glider, sets its tail so that it flies by itself, and lets it glide in still air. Then it says how far it gets, how fast it is, how much ballast it needs and where, and whether it rights itself. About five seconds.

For gliders of 0.6 to 1.4 m across, up to 0.95 m long and 0.5 kg, without an engine or moving parts.

## The file

- `parameters`: the `wing`, the `fuselage` and the `tail`, in m and degrees. `kind` of the tail is `conventional`, `T` or `V`; a V tail has the sizes that begin with `vt_` in place of the others. `naca` is the section of the wing.
- `request`: what it carries, how high it starts, how big, heavy and fast it may be, and in `materials` what each square metre weighs.
- `placement`: where the wing, the payload and the ballast are. Uyan finds these by itself and saves them in `glider.json`.
- `flight_conditions`: leave it out, or ask for the forces at one speed and angle, with nothing moved:

```json
{"flight_conditions": {"mode": "specified", "airspeed_m_s": 7, "alpha_deg": 6, "beta_deg": 3, "altitude_m": 1500}}
```

## How it is worked out

| | With |
|---|---|
| Lift, drag and trim | [AeroSandbox](https://github.com/peterdsharpe/AeroSandbox) 4.2.10, AeroBuildup, with [NeuralFoil](https://github.com/peterdsharpe/NeuralFoil) 0.3.3 for the sections |
| Where it balances, and how it rights itself | A vortex lattice for wing and tail, with what the body adds |
| Swaying, rolling and turning | The small motions around the glide, from those forces and its inertia |
| Weight | The area of every part times what a square metre of it weighs |

The limits are in `src/uyan/gliders/model/config.py`: for example a static margin of 5 to 20 %, at most 85 % of the greatest lift, a Reynolds number of at least 30,000 and at most 9 m/s.

The distance is the height times the glide ratio, as if the glider glided steadily from the first moment.

## How good it is

It is for telling a good layout from a bad one before anything is built. Areas, balance, tail sizes and the sorting of motions are held to sums by hand (`tests/gliders/test_model.py`). The glide itself was never compared with a flight, so:

- A small difference between two gliders can be less than the error.
- The greatest lift is read off a grid of angles from -2 to 14 degrees.
- It says nothing of strength, stiffness, flutter, the launch, gusts, wind, the ground, bending wings or the landing.
- It does not prove that every slow motion up and down dies out.

Mirum gives 115.4 m from 10 m up for the example, and so does Uyan.
