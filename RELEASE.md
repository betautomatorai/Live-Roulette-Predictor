# Live Roulette Predictor — Can We Call the Next Spin After 10,000+ Rounds?

[![Live Roulette Predictor research cover](https://raw.githubusercontent.com/betautomatorai/Live-Roulette-Predictor/main/docs/wheellab.png)](https://github.com/betautomatorai/Live-Roulette-Predictor/blob/main/research/rounds.csv#L436-L450)

At BetAutomator, we checked **10,000+ roulette rounds individually**. That broader work led to WheelLab. This repository publishes **864 recorded outcomes** for anyone to inspect. The walk-forward test scores **621** of them after using the first 243 as history. The larger collection is not included in these scores.

**WheelLab 1.0.0 by BetAutomator** brings computer vision, live ball and rotor tracking, sector comparisons and local reports to Windows x64. The 15 misses shown above come from a historical walk-forward replay.

[Website](https://betautomator.com/) · [YouTube](https://www.youtube.com/@betautomator) · [Source and formulas](https://github.com/betautomatorai/Live-Roulette-Predictor/tree/v1.0.0/engine)

## Download and verify

Choose **WheelLab-Setup-1.0.0-x64.exe** for a Windows installation or **WheelLab-Portable-1.0.0-x64.exe** to run without installing. Both are unsigned and include the Python worker. Verify SHA-256 against SHA256SUMS.txt before launching.

[Start here](https://github.com/betautomatorai/Live-Roulette-Predictor/blob/v1.0.0/docs/USER-GUIDE.md) · [Optional AI setup](https://github.com/betautomatorai/Live-Roulette-Predictor/blob/v1.0.0/docs/AI.md) · [Research and limitations](https://github.com/betautomatorai/Live-Roulette-Predictor/blob/v1.0.0/docs/RESEARCH.md)

The 12-pocket schedule fit 551 of 864 historical rounds. Refitting on past data alone yielded 214 hits in 621 later rounds and 15 consecutive misses. No reliable advantage or miss limit was established. This release includes de-identified outcomes and replay code. AI reviews motion quality on request. No account is bundled and the app places no wagers.
