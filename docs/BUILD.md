# Build WheelLab on Windows x64

Install Git, Node.js 22 LTS with npm, and 64-bit Python 3.13 with pip. Use PowerShell in a fresh checkout on a machine with internet access. Verify that python --version points to 3.13. No API credentials are needed.

~~~powershell
git clone https://github.com/betautomatorai/Live-Roulette-Predictor.git
cd Live-Roulette-Predictor
git checkout v1.0.0
./scripts/bootstrap.ps1
npm.cmd test
.build/python/python.exe scripts/replay.py
npm.cmd start
~~~

Close the development window before packaging. The bootstrap downloads the embedded interpreter, verifies its hash and signature, installs binary Python dependencies, installs the npm lockfile with lifecycle scripts disabled, then explicitly installs Electron. If a download fails, verify your network and try a fresh checkout. Do not bypass a failed signature check.

~~~powershell
npm.cmd run pack
Get-ChildItem dist/*.exe | Get-FileHash -Algorithm SHA256
$process = Start-Process -FilePath .\dist\win-unpacked\WheelLab.exe -ArgumentList '--self-test' -Wait -PassThru -WindowStyle Hidden
$process.ExitCode
~~~

Expect exit code 0. The NSIS installer and portable executable appear in dist. The packaging tool may fetch NSIS on first use. Local builds are unsigned and can differ byte-for-byte. Use checksums for the particular release you downloaded.

## Project map

- browser.cjs manages the Electron window, page, worker and account connection. toolbar.cjs renders the measurement and scoring cards.
- engine/browser_worker.py coordinates Python analysis. See [research](RESEARCH.md) for individual model files and optional dependencies. The optional calendar suite can skip without Swiss Ephemeris.
- electron-builder.yml lists packaged resources. Keep local sessions and authentication outside this list.
- scripts/replay.py uses the published outcomes and checks every reported schedule flag. Run without Python optimization so assertions remain enabled.

For release testing, verify both executables on a clean Windows account, check the portable self-test, try a permitted recording, inspect numeric output and confirm logs remain separate from the install folder. Test sign-in only with your own account.
