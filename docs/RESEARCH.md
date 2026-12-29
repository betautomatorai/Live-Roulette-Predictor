# Research notebook

## The question

Does a small historical miss streak survive when future numbers are hidden? Our strongest example of overfitting came from a deterministic schedule. It can minimize misses on a dataset it has already seen. Its walk-forward evaluation produced a run of fifteen misses.

## Evidence and boundaries

BetAutomator reports individually checking more than 10,000 roulette rounds across its broader research. This total is a team-reported count. The public ledger cannot independently verify it. All performance figures below use the stated experimental samples, never the broader count.

The public [ledger](../research/rounds.csv) holds 864 ordered, recorded single-zero outcomes. The first 843 combined five capture sessions, including 24 readable outcomes excluded from the 819 scored motion calls. The last 21 extended that sequence. These are machine-read observations, including reviewed corrections. They are not an uninterrupted or independently certified wheel history. We removed identifiers, time of day, aliases, page addresses and raw recordings. The historical archive cannot reconstruct missing outcomes.

| Experiment | Historical sample | Hits | Longest run of misses |
|---|---:|---:|---:|
| Five-step schedule fitted retrospectively | 843 | 284 | 7 |
| 60-step schedule fitted retrospectively | 843 | 384 | 3 |
| 60-step subsequent trial | 21 | 4 | 14 |
| Revised 180-step fit | 864 | 551 | 2 |
| Revised 180-step walk-forward | 621 | 214 | 15 |
| Final 21 within that walk-forward test | 21 | 8 | 5 |

The 21-round subset is included in the forward row. Do not add its hits again. Forward evaluation retrains before each 60-round block from prefix sizes 243, 303, …, 843. This is a retrospective walk-forward audit. Multiple formulas were developed against overlapping historical data, so selection effects remain. For a fair wheel the per-spin baseline is 12/37. Random outcomes can produce long runs. Test on independent data before interpreting any signal.

### Replay

Run [scripts/replay.py](../scripts/replay.py) as shown in the README. It checks each 60-step flag, recreates the 180-step fit, compares the stored schedule and checks every forward flag. The 60-step flags cover the first 843 observations. Forward flags begin at round 244. A blank field means outside the experiment. `1` means the observed number appeared in the selected set. `0` means a miss. The recorded 180-step schedule remains fixed in the desktop app. The retraining experiment is offline only.

## Formula map

### Geometry and rotation

[calibrate.py](../engine/calibrate.py) defines clockwise European order beginning at green zero. [motion.py](../engine/motion.py), [view_fit.py](../engine/view_fit.py), [angle.py](../engine/angle.py) and [selective.py](../engine/selective.py) describe camera geometry, annular traces and view changes. A full turn is one unit. Unwrap phase before differentiating, then multiply turns per second by 60 for signed RPM. The rotor-relative coordinate is the ball phase minus the zero phase, modulo one. A normalized position times 37 gives a wheel index. A hidden zero, unstable geometry or unknown camera direction can invalidate the mapping.

For a center index c and width w, take the w consecutive clockwise positions beginning at c minus floor((w−1)/2), wrapping modulo 37. Signed position error is ((actualIndex−centerIndex+18) mod 37)−18. The asymmetry for an even width is intentional.

### Motion and release hypotheses

- [early.py](../engine/early.py) checks rim crossings, direction, age and consistency. It estimates exponential speed decay from the log speed ratio over elapsed time, blends with a reference rate and clips the resulting rate to 0.035–0.13. It extrapolates relative phase to a provisional 27.3 RPM threshold.
- [trial.py](../engine/trial.py) fits early unwrapped ball and rotor traces, checks residuals and estimates the last visible pass using timing interpolation. Bounce and deflection remain uncontrolled.
- [launch.py](../engine/launch.py), [drop_trace.py](../engine/drop_trace.py), [rpm_review.py](../engine/rpm_review.py) and [speed_trial.py](../engine/speed_trial.py) explore release position, motion onset, zero age, drift and speed-matched segments. Missing release observations are unknown.
- [prior_motion.py](../engine/prior_motion.py) uses previous-spin geometry, direction-normalized pocket displacement and inverse-square similarity. Training pairs require a gap greater than 20 and less than 58 seconds. At least five pairs and a usable clock are required.
- [presence.py](../engine/presence.py) and [dealer.py](../engine/dealer.py) use transient position and speed changes as possible shift markers. Movement can be a false alarm. These do not identify a person.

### Adaptive groups and schedules

[Browser sectors](../engine/browser_sectors.py) uses dynamic programming to maximize observed counts over separated runs of two to four contiguous pockets totaling exactly 12. At least one of the first five cells must be a gap. Cutting at each possible gap converts the circular search to a linear one. The best coverage is selected on the measured history. In one 84-read snapshot the winning groups covered 47/84. This is descriptive selection bias. The live trial stores the previous groups before scoring, then updates the counts with verified outcomes, up to a rolling 500. A visible history label does not guarantee 500 readable outcomes.

[streak_fit.py](../engine/streak_fit.py) encodes overlapping windows as bit sets. It chooses a start position for each repeating phase to cover every fitting window with a hit. [fit_goal180.py](../engine/fit_goal180.py) then minimizes uncovered triples, adjacent misses and total misses, preserving the target on the training set. [cycle60.py](../engine/cycle60.py) is archived for reproducibility. It is absent from the live dashboard. [goal180.py](../engine/goal180.py) advances only on admissible results. The historical five-phase start indices were 19, 8, 23, 32 and 27. Historical audit utilities expecting project logs are retained for inspection. Use the public replay for the portable dataset.

### Model comparisons

[Width study](../research/width-comparison.csv) compares 412 matched calls. At 12 pockets Math had 146 hits, Astra 141, Limited 143 and individual pockets 142. At 8 pockets they had 90, 93, 98 and 96 respectively. These use different widths and chance baselines. [blend_trial.py](../engine/blend_trial.py) moves 33% along the shortest signed arc from the historical Astra center toward the math center and rounds down. [sector_density.py](../engine/sector_density.py) covers alternatives to a single contiguous sector. The original model outputs and endpoint responses cannot be regenerated from outcomes alone. The public AI connector only reviews numeric motion.

See the [model audit](../research/model-audit.csv), [speed comparison](../research/speed-comparison.csv), [launch comparison](../research/launch-summary.csv) and [seven-round windows](../research/seven-report.csv). Their denominators differ because missing, late or unmatched observations are excluded. Overlapping failed windows are not independent losing streaks. A valid research-only response can arrive before a result without being on time against a clock.

### Time labels and negative controls

[Panchangam](../research/summary.csv), [Hora](../research/hora-summary.csv), [Jamakol weighting](../research/jamakol-summary.csv) and [direct sign mapping](../research/jamakol-wheel-summary.csv) were exploratory time labels. Under the tested convention Arudam advances six degrees per minute and repeats hourly. Mapping 12 signs clockwise from zero is arbitrary. Weighting three signs produced 353/819 at 15 pockets versus 350/819 for history. A direct sign center gave 356/819 and a longest miss run of 12. No causal or predictive advantage was established.

The calendar code records a Bengaluru example and a narrow Margazhi date range. Optional Swiss Ephemeris software is excluded from the installer. The historical summary files are available without it. Reference-video analysis scripts require private inputs that are intentionally omitted.

## Data-quality failure we observed

The early dashboard reported two consecutive misses across seven scored predictions while many intervening spins were missing. A reader could lock onto a lower history row or a partial strip. A reconstructed per-round replay indicated at least seven misses on the available sequence. The displayed sector sometimes held through multiple rounds. Counting only verified observations and advancing on every physical round answer different questions. We added alignment tests, separate unscored counts and previous-selection scoring. These changes reduce ambiguity, but do not guarantee every read.

For future experiments, freeze the code and model before collecting data. Save the selection time, verify the result independently, report how many outcomes were unreadable, and avoid overwriting prior decisions. Compare against a fixed-width baseline and report skipped rounds alongside streaks.
