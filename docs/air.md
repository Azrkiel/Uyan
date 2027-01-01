# Test air: bodies, aerofoils, wings

```bash
uyan example body my-body.json    # also airfoil, wing: a file to change
uyan test my-body.json
```

| Test | How | Needs |
|---|---|---|
| `body` | Source panels for the air outside, the layer on the skin by the integral methods of Thwaites, Michel and Head, a track that moves below. Under a second | |
| `airfoil` | XFOIL at every angle that you ask for | [XFOIL](https://web.mit.edu/drela/Public/web/xfoil/) |
| `wing` | The lifting line for lift and the drag that it costs; the standard atmosphere, FAR 23 turns and gusts, and a spar of two caps and webs for strength | AVL if you have it, as a second opinion |

XFOIL is looked for on the PATH, in `UYAN_XFOIL_BIN` and with `--xfoil`; [AVL](https://web.mit.edu/drela/Public/web/avl/) on the PATH, in `UYAN_AVL_BIN` and with `--avl`. On Linux `python tools/native/build.py --directory FOLDER` builds both from their pinned sources, without a screen. Ubuntu's own `xfoil` package is no good here: it stops with a floating point error.

## The files

**`body`**, in mm: `stations` from nose to tail, each with its place `x`, its `width`, the heights of its `top` and `bottom` above the track and of its `wide`st line, and how full its corners are (`top_power` and `bottom_power`: 2 is an ellipse, 4 nearly a rounded box). `round_nose` and `round_tail` say which ends close to a tip; that end's width is 0. `rough_from_mm` is where the layer is made rough on purpose. `most_drag_n` and `least_downforce_n` are limits to check, if you have any.

**`airfoil`**: `naca` with four digits, or `points` round the section in order from its trailing edge, in any size. `reynolds`, `mach`, `n_crit` (9 is a calm wind tunnel), and the angles. Limits: `least_lift`, `least_lift_over_drag`.

**`wing`**, in m, kg and degrees: `ribs` from the middle to the tip, how much its section lifts for each radian and where it does not lift (the `airfoil` test prints both), its weight, speed, height and category, and its `spar`. Metals: `AL2024-T3`, `AL7075-T6`, `AL6061-T6`, `TI-6AL-4V`, `STEEL-4130`.

## How good they are

**`body`.** Against theory: the pressure on a sphere and on an ellipsoid six times as long as wide, and the friction of a flat plate (`tests/air/test_body.py`). What happens behind a flat tail, the vortices of a lifting body and the ratio of the lift itself are rules with one fitted number each. They were fitted to four car bodies solved in 3D with OpenFOAM (k-omega SST, about 355,000 cells for half a body, moving track, 20 m/s). The same four, so this shows the fit and not a prediction:

| Body, drag area in mm2 | OpenFOAM | Quick estimate |
|---|---|---|
| Closing to a small tail | 360 | 383 |
| Blunt tail, little downforce | 639 | 671 |
| Waist, wheels meant to be outside | 546 | 487 |
| Blunt tail, much downforce | 1021 | 733 |

So it ranks bodies well, is within about 15 % on calm ones, and is too kind to a body that sucks itself to the track. It sees outlines, not details: wheel wells, gaps and wheels are not there. Neither method was compared with a wind tunnel.

**`airfoil`.** XFOIL is as good as it is everywhere: fine where the air stays on, a guess past the angle where it lets go. The tests hold it to known values of NACA 0012 at a Reynolds number of a million.

**`wing`.** For sizing, and no proof that a wing is safe. The lifting line gives an elliptic wing its exact answer, which the tests check, and knows no sweep, no height and no skin. One lift slope stands for the whole span. The spar check knows pull in the caps and shear in the webs: buckling, joints, twisting and fatigue were not looked at, and the lift is taken as spread like an ellipse.
