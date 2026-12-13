# Analytical checks and Figure S4

Run these commands from this directory, within either the full repository or the extracted revision supplement. The verification script uses the Python 3.12 standard library. The figure script also uses NumPy, Matplotlib and Pillow. Matplotlib selects an available sans serif font, so text metrics can vary slightly across installations.

~~~sh
python verify_equations.py --out rerun
python plot_s4.py --out rerun/figures
~~~

Omitting `--out` from the first command verifies the input data without writing results. Generated CSV files can be compared with the three reference tables in `expected/`. Capacities are tonnes of CO₂ per day. Headroom and both threshold columns are fractions of mean CO₂ demand. Blank frozen rates denote levels at which the script makes no frozen schedule comparison. Blank January outcomes denote unexecuted hours.

## What the scripts check

* **Reference capacities.** At each of eight headroom levels for each of the two reference durations, construct both a flat schedule and a schedule with one synthesis rate per day. Check all 1,440 hours for ramp and load restrictions, the online PEM output interval at constant hydrogen stock, supply ceilings, storage limits before collection, all daily withdrawals and terminal restoration. Compare the two constructions with the four corresponding optimized rates at 15% recovery headroom and the frozen schedule with the peak of its archived backup trace. The CSV also records the capacity difference against flat operation.
* **Reserve screen.** Recalculate the inventory and ramp bounds on the retained grid of 69 distinct configurations. A full opening product tank conflicts with terminal collection in ten cases. A collection before backup arrives fails in two. The stock bound matches 55 feasible optima and the ramp screen explains the other two. Agreement on this grid is a numerical observation.
* **Surprise interruptions.** Use four archived executions to verify the next collection bound and the first three hours of minimum carbon use after seven days of ordinary dispatch. Verify the common May actions through the earlier repair, the timing of deficits, and the identity connecting cumulative shortfall, available feed and residual stock at repair. These checks use the recorded controller trajectories. The separate controller scripts in the parent revision package perform optimization and detailed replay.
* **Figure S4.** Plot the piecewise analytical rates under immediate backup for the reference designs. The square and circle mark analytical thresholds. The figure script produces vector PDF and SVG, a 600 dpi PNG and a 1200 dpi RGB TIFF.

## Inputs and provenance

The scripts read the sizing summary, frozen schedules and executed trajectories under `../results/`. The original deterministic grid is copied byte for byte from `published_results/normalized_reserve_screen/unique_scenarios.csv` in the [public v1.1.0 archive](https://doi.org/10.5281/zenodo.24603279) into `inputs/` so that the standalone revision supplement contains the same evidence. The script checks its SHA-256 digest before use. The calculations require no external workbook or network access.

