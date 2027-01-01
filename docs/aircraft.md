# Test small aircraft in depth

Three tests. `uyan example NAME my.json` writes a file to change for each.

| Test | Asks |
|---|---|
| `glider-build` | What is left of a [glider](gliders.md) once its parts are made, measured and weighed? |
| `layout` | Does a swept wing without a tail, a small wing in front or two wings in a row balance, and what do its controls do? |
| `aircraft` | How does an aircraft move after a push, and does that die out? |

## `glider-build`

```bash
uyan test my-build                     # the folder in which Mirum saved one, its design.json, or a glider-build.json from here
uyan test my-build --second-opinion    # also ask XFOIL and AVL
```

It balances the glider with the weights of the way it is built (`sheet_foam`, `balsa`, `fdm_lwpla`, `fdm_pla`, `hybrid`), makes each part as a closed mesh, and measures weight, balance and inertia again from those meshes. Then it flies the glider again with what it measured. It fails a glider that weighs over 5 % more or less than planned, whose spar sticks out of its wing or does not stand the launch, or that no longer balances.

`requirements` is the mission: launch, wind or lift, size limits, what it carries and how it is built. `construction` is `screening_oml` (one straight rod, weight by area), `foam_core_wing_v1` (solid foam with a channel for the rod) or `segmented_foam_wing_v1` (a bent wing with four rods, three sleeves and glue). With one straight rod a wing that is raised toward its tips always fails: the rod would come out of it.

The distance comes as a middle and a range that holds eight of ten cases. The range is made from judged doubts (18 % in the drag of the skin, 10 % in the greatest lift, 8 % in how well the wing spreads its lift, 8 to 15 % in weight), not from flights.

### The second opinion

The other way shares no aerodynamics with the first: XFOIL for each section, a lifting line with every wing and tail, a slender body, and AVL for stability. It works for `screening_oml` and needs both programs (see [air](air.md)). Its answer comes with a margin of at least 10 % for what the model leaves out.

`uyan compare glider-build` runs three reference gliders through it, with a conventional, a T and a V tail. Each has to come out sound, and its twin with the weight too far back has to be refused.

### How good it is

No glider from here was ever flown and compared. Nothing that passes is ready to be made: the meshes are outer shapes. Glue, twisting, gusts, landing, bending wings and the way the foam hands its load to the rods were not proved. A section is trusted from a Reynolds number of 30,000. Mirum's own later study wants at least 50,000 and a confidence of 0.8, since XFOIL and NeuralFoil part ways below that. Look at the Reynolds numbers of a small, slow tail before you lean on a result.

## `layout`

`family` is `tailless_swept`, `canard` or `tandem`, with its `parameters`. It looks for the angle at which the aircraft balances with its controls in the middle, with a vortex lattice on two meshes, and then moves each control by 2 degrees. The meshes are the finest that the method takes, 6 and 9 pieces along each part of a wing and across it. They have to agree within half a degree, 5 % in speed and 2 % in static margin. On coarser ones the swept wing came out a degree apart.

There is no friction in it. So it says nothing of glide, of letting go of the air or of the body, and not whether the controls are strong enough. `src/uyan/aircraft/glider/families/physics` can work those out once somebody has the data: section data for every control angle, the body, the joints, the servos and hinges, and measured weights. Until then it answers "not supported" and never puts a zero in its place. In Mirum no layout of this kind has passed.

## `aircraft`

Give the coefficients of an aircraft without an engine, its mass and its inertia. Uyan finds steady flight, pushes it a little every way, and sorts what follows into the five motions every aircraft has. Nothing is assumed: a coefficient that is missing is asked for.

- `coefficients`: as in any textbook, angles and deflections in radians, turning rates made free of size with the span or the chord. `CD` is `CD0 + k CL²`.
- `speed_m_s` with `trim_with`: hold this speed with that control. Without it, the speed is the one at which the aircraft glides by itself.
- `delayed`: how the air lags behind a quick change of angle. Without it the quick nodding is off, and the note says so.
- `limits`: the least damping, the longest time to settle, the shortest time in which a turn may get twice as strong. Left out, the limits are those of Mirum's gliders: a damping of 0.05 in swaying, and 8 seconds.

The equations are held to a published case: a Boeing 747 at 40,000 ft and Mach 0.8 (derivatives of Etkin and Reid, motions as printed in MIT 16.61, 2003). All five motions come out as printed, to the last digit. See them with `uyan compare aircraft`. That shows that the equations are right, not that your coefficients are. Small pushes only: no stall, no bending, no gusts.
