# Live Roulette Predictor — Can We Call the Next Spin After 10,000+ Rounds?

[![Live Roulette Predictor by BetAutomator. The walk-forward replay hit 214 of 621 rounds. The longest miss streak ran from round 435 to 449.](docs/wheellab.png)](research/rounds.csv#L436-L450)

<p align="center">
  <a href="https://github.com/betautomatorai/Live-Roulette-Predictor/releases/latest"><img alt="Latest version" src="https://img.shields.io/github/v/release/betautomatorai/Live-Roulette-Predictor?style=flat-square&amp;color=10b981"></a>
  <a href="https://github.com/betautomatorai/Live-Roulette-Predictor/releases"><img alt="GitHub downloads" src="https://img.shields.io/github/downloads/betautomatorai/Live-Roulette-Predictor/total?style=flat-square&amp;color=0891b2"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-14b8a6?style=flat-square"></a>
  <a href="https://www.youtube.com/@betautomator"><img alt="BetAutomator YouTube" src="https://img.shields.io/badge/YouTube-BetAutomator-FF0033?style=flat-square&amp;logo=youtube"></a>
</p>

At BetAutomator, we checked **10,000+ roulette rounds individually**. That broader work led to WheelLab. This repository publishes **864 recorded outcomes** for anyone to inspect. The walk-forward test scores **621** of them after using the first 243 as history. The larger collection is not included in these scores.

**WheelLab** is BetAutomator’s open-source Windows lab for tracking a roulette ball and rotor with computer vision. It measures speed, maps the green zero and compares predictions with the numbers that actually landed. The desktop app runs locally and places no bets.

| Get WheelLab for Windows x64 | What you get |
|---|---|
| [**Download installer**](https://github.com/betautomatorai/Live-Roulette-Predictor/releases/download/v1.0.0/WheelLab-Setup-1.0.0-x64.exe) | Setup wizard with the browser and Python worker included |
| [**Download portable EXE**](https://github.com/betautomatorai/Live-Roulette-Predictor/releases/download/v1.0.0/WheelLab-Portable-1.0.0-x64.exe) | Run without installation. Measurements stay in your Windows profile |
| [Verify checksums](https://github.com/betautomatorai/Live-Roulette-Predictor/releases/download/v1.0.0/SHA256SUMS.txt) · [First run](docs/USER-GUIDE.md) | Both files are unsigned. Check the SHA-256 hash before opening |

## The two-miss result that fooled us

We gave a formula the results of 864 recorded spins and let it choose a repeating schedule of 12 pockets per spin. On that same history, its worst streak was just **two misses**.

Then we replayed the history in order. Starting after round 243, we refitted the formula every 60 rounds using only what had happened so far. At [round 435](research/rounds.csv#L436-L450), the misses began. The next hit came at round 450.

That **15-spin streak** happened in a historical replay. The live desktop app uses a frozen schedule. You can [inspect the formula](engine/fit_goal180.py), [read the experiment design](docs/RESEARCH.md) or [run the replay](#reproduce-the-headline) without an account.

![WheelLab comparison of historical and walk-forward hit rates for 12 pockets](docs/results.svg)

| Twelve-pocket experiment | Hits | Hit rate | Longest miss streak |
|---|---:|---:|---:|
| 60-step schedule fitted on known outcomes | 384 / 843 | 45.55% | 3 |
| 180-step schedule fitted on known outcomes | 551 / 864 | 63.77% | 2 |
| 180-step algorithm retrained on past data only | 214 / 621 | 34.46% | 15 |

The same historical dataset informed method development. A fair, independent single-zero wheel gives any preselected 12 pockets a 12/37 or 32.43% hit probability. These results do not establish a reliable edge or a cap on misses. The app makes no wagers.

## Start in three steps

1. Choose the installer or portable EXE for Windows x64. Both contain Electron and Python. The files are **unsigned**. Verify their SHA-256 hashes against the release before running. Follow your system's security guidance.
2. Open a permitted recording or demonstration stream using its HTTP or HTTPS page address in WheelLab. Play it, make the wheel visible and click **Start**. Use only sources you have permission to analyze.
3. Check the signed RPM readings and **Research** view. Use **Stop** before changing tables. **Logs** opens the numeric session. **Report** opens the analysis after a segment closes.

No account is required for local analysis. **Connect AI** optionally uses your own Codex sign-in or API key for motion-quality summaries. **Ask Astra** is manual. No AI outcome service is enabled in this release.

## What is inside

- An isolated browser with transient frame processing, signed ball and rotor speeds, green-zero registration, reference-angle estimation and camera transition handling.
- Early and overhead motion models, previous-spin comparisons, adaptive short sectors, individual result cards and a frozen schedule experiment.
- A record of missed reads and disagreements. Historical and forward scores use separate denominators. Always inspect coverage before quoting a streak.
- Research code for circular blending, launch timing, alternative sector widths, time labels and failed hypotheses. See the [formula map](docs/RESEARCH.md).
- A [round-by-round dataset](research/rounds.csv) stripped of account data, session identifiers, URLs, timestamps and recordings.

## Guides

[Installation, controls and troubleshooting](docs/USER-GUIDE.md) · [Connect your own AI](docs/AI.md) · [Build and reproduce](docs/BUILD.md) · [Research and limitations](docs/RESEARCH.md) · [Security and data](SECURITY.md) · [Third-party notices](NOTICE.md)

## Reproduce the headline

From a Windows x64 checkout with Python 3.13 installed, run these commands in PowerShell. No live stream, account or API call is required.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\replay.py
```

The replay checks all stored flags and the frozen schedule. [Contributions](CONTRIBUTING.md) that improve detection, independent evaluation or data quality are welcome.

Original WheelLab code is released under the [MIT license](LICENSE). Third-party components retain their own licenses.

## BetAutomator channels

| Official channel | Find us |
|---|---|
| [<img src="docs/betautomator.svg" width="44" alt="BetAutomator">](https://betautomator.com/) | [BetAutomator website](https://betautomator.com/) · [Roulette simulator](https://betautomator.com/tools/roulette-simulator) |
| [<img src="docs/betautomator-youtube.jpg" width="44" alt="YouTube channel avatar">](https://www.youtube.com/@betautomator) | [BetAutomator on YouTube](https://www.youtube.com/@betautomator) · [Live channel on Kick](https://kick.com/betautomator) |

WheelLab is a standalone research project. No BetAutomator subscription is required. The site and channel marks identify their respective owners. See [notices](NOTICE.md).

Found a tracking problem? [Report a bug](https://github.com/betautomatorai/Live-Roulette-Predictor/issues/new/choose) with a minimal, anonymized example. Please leave out account details, browser profiles and private recordings.
