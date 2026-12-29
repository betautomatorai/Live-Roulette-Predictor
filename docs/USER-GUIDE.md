# Using WheelLab

## Install and verify

Download one executable and SHA256SUMS.txt from the [release](https://github.com/betautomatorai/Live-Roulette-Predictor/releases/tag/v1.0.0). The setup wizard installs a local copy. The portable version extracts temporarily on launch and keeps your measurements in your Windows profile. Neither version needs administrative access for normal use. Both use the same profile.

In the download directory, run `Get-FileHash .\WheelLab-Setup-1.0.0-x64.exe -Algorithm SHA256` or substitute the portable filename. Compare every character. If the values differ, discard the file. The hash checks integrity relative to the release. These binaries have no publisher signature.

## Capture

1. Open your own permitted video or simulation in a web page. For a local HTML page with an embedded video, serve its dedicated folder with `python -m http.server 8000 --bind 127.0.0.1` and open `http://127.0.0.1:8000/`. Avoid serving a folder containing private data.
2. Start playback. Prefer a single-zero European wheel with a clear rim, the green pocket in view and minimal overlays. Press **Start**. Capture is limited to the embedded viewport. WheelLab does not scroll, place bets or operate the page for you.
3. Leave several camera views for calibration. The worker estimates geometry, tracks circular motion and detects changes of view. A partially occluded wheel, a different number order, an American double-zero table, edited playback or poor frame rate can invalidate measurements.
4. Use **Sector** to choose the next motion width between 5 and 18. The 12-pocket schedule and repeating sectors keep their own fixed width. Locked selections stay unchanged until settlement.
5. Check **Research** for model comparisons, tracking and shift observations. The optional alias is a local label. A possible handover is a movement heuristic and does not establish who a person is.
6. Stop before switching sources. Avoid closing during an unfinished spin. The worker attempts to continue minimized, but sources may pause. A five-minute measurement timeout can stop capture and close the window.

## Reading the cards

| Label | Meaning |
|---|---|
| Ball / Rotor | Signed RPM from visible movement. A blank value means insufficient evidence. |
| Exact / Sector | The center or another pocket in the locked set matched. Exact hits count once in the overall hit rate. |
| Unscored | No confirmed result, no eligible selection, conflicting readings or timing failure. Never interpret this as a hit. |
| Run / Max | Current and longest miss runs on scored observations only. Unobserved spins can hide longer physical streaks. |
| Goal · Max 2 misses | A research target. The fixed 180-step sequence begins at step 145 and continues across sessions on this installation. The target has failed forward testing. |
| Repeating sectors | Up to 500 readable outcomes, beginning with a snapshot of visible history and appending later verified outcomes. Groups cover 12 distinct pockets. Past coverage is selected on the same numbers. Live scores use the preceding selection. |

The history reader expects a specific 11-column layout. It needs at least 12 readable seed outcomes. Only visible cells can be read. A page labelled Last 500 may display far fewer. An unaligned page, scroll or logo overlay can prevent reading. Wait for a verified shift and do not use missing readings as outcome labels.

## Local files

Open `%APPDATA%\WheelLab-Research`. Each folder in `sessions` represents a capture. Useful files include `samples.csv`, `spins.csv`, `scores.csv`, `research-rounds.csv`, `mini-sectors.json` and `review-*.txt`. Some are created only when eligible. HTML reports are in `analysis`. Close the app and back up your own files before deleting a session. Removing sessions changes derived totals and schedule position.

## Troubleshooting

- No ball RPM — verify playback speed and visibility. The wheel can be readable while the ball is hidden. A countdown alone is insufficient.
- History appears stuck — compare the latest scored spin with the unscored count and inspect `result-checks.csv`. The reader requires repeated consistent digits and a corresponding history shift.
- Blank page — the embedded browser disables downloads and permission prompts. Protected video and some sign-ins may not work. Use a permitted source instead of bypassing restrictions.
- No report — allow a segment to end. Check the Logs folder for numeric rows.
- AI unavailable — see [connection steps](AI.md). Local capture is independent.
- Updates — download a new version manually from Releases. Back up local sessions first. No automatic downloader is enabled.
