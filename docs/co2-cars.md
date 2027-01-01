# Test a CO2 race car

```bash
uyan test my-car                   # the folder in which Mirum saved a car, or its race-car.json
uyan test my-car --beat 0.95       # against a time
uyan example co2-car my-car.json   # the fastest car that Mirum found, to change
```

It says how long the car takes down its 20 m and how sure that is, whether it keeps to each rule of its season, where its drag comes from, what every part weighs, and whether all four wheels stay on the track.

## The rules

From the Technology Student Association's High School guide for the 2025 and 2026 national conferences, Dragster Design, pages 164 and 165, restated as numbers in `src/uyan/dragsters/race/rules.py`. Seasons differ in length and least mass. The last column is the best car that Mirum found, in `src/uyan/dragsters/race/cars`:

| Season | Length | Least mass without cartridge | Its time |
|---|---|---|---|
| 2025 | 280 to 290 mm | 35 g | 0.851 s |
| 2026 | 250 to 260 mm | 50 g | 1.005 s |
| 2027 | 250 to 260 mm | 50 g | 1.004 s |

2027 also wants one axle's wheels inside the body and the other's outside, TSA's posted theme. Its length and mass are the 2026 numbers: the 2027 guide is for members only and was not read.

## What the time is made of

`src/uyan/dragsters/race/run.py` follows the car down the track in steps of 0.2 ms.

| | Where it comes from |
|---|---|
| Push | 9.2 N, falling by a factor e every 0.25 s, for 0.5 s: a published fit to measured Pitsco 8 g cartridges ([AeroTune](https://github.com/JP7000/aerotune), MIT licence) |
| Cartridge | 20.5 g shell and 8 g gas that leaves on the way (makers' data sheets) |
| Mass | Every part's volume and density. Turning wheels count twice: once as mass, once for their spin |
| Air | The [smooth body](air.md) test for the body, plus what wheels, wells, eyes and cartridge add in 3D solutions |
| Track | Rolling 0.6 to 1.8 % of the load, ball bearings, 0.005 to 0.04 N of guide line |
| Balance | Load on both axles all the way, from weight, push above the balance point, and lift |

At 35 g, 1 g costs about 10 ms, and so does 1 g more of rolling mass. 100 mm2 of drag area cost 5.4 ms.

## How far off it is

Eight cars that Mirum's search found were solved in 3D (OpenFOAM, k-omega SST, half a car with about 350,000 cells, moving track, turning wheels, 20 m/s), after the quick estimate was last corrected. Drag area in mm2 without screw eyes:

| | 2025 winner | f1 | f2 | f3 | h1 | h2 | 2026 | 2027 |
|---|---|---|---|---|---|---|---|---|
| Quick | 686 | 694 | 726 | 656 | 694 | 675 | 642 | 644 |
| 3D | 723 | 695 | 757 | 913 | 711 | 742 | 742 | 725 |

It is too kind by 0 to 15 %, and by 39 % once, where the body closed too fast and the air let go. So a car of your own, which gets the quick estimate, may be a few milliseconds slower than it says. The three cars above carry their 3D numbers as long as nothing in them is changed. One mesh size was used, so its own error is not known.

A check on a car that has nothing to do with these: F1 in Schools cars of about 50 g ran 20 m in 1.003 s at best before launch systems came (2015, constructorsf1.com). The model gives 1.007 s for such a car.

| | |
|---|---|
| Calculated and checked a second way | Drag and lift, as above |
| Calculated from published measurements | The push of the cartridge |
| Assumed, within a wide range | Rolling friction, bearings, the guide line, the weight of glue, sealer and paint (1.5 g) |
| Not known without a wind tunnel or a track | The true drag to better than about 10 %, how much of the skin stays laminar, your cartridge batch, how straight the car runs on its line, how strong this wood is |

Each car is raced 4,000 times with all of these drawn at random within stated ranges (`src/uyan/dragsters/race/spread.py`), and the band is reported. For the 2025 car: 0.851 s, likely (90 %) between 0.804 and 0.933 s. The widest unknown is the push of the cartridge: it alone spreads the time from 0.81 to 0.93 s. A predicted time is not a race won.

Mirum also searches for cars, draws them as solids, and measures the rules again on those. Whether two drawn parts touch is checked there, not here.
