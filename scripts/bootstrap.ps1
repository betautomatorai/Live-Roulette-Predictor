$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force .build | Out-Null
$zip='.build/python.zip'
Invoke-WebRequest https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip -OutFile $zip
if ((Get-FileHash $zip).Hash -ne '76F238F606250C87C6BEAC75DCCD35EE99070A13490555936ABB6CB64ECCE3D0') {throw 'Embedded Python checksum mismatch'}
if (Test-Path .build/python) {throw 'Please run the bootstrap in a clean checkout'}
Expand-Archive $zip .build/python
if ((Get-AuthenticodeSignature .build/python/python.exe).Status -ne 'Valid') {throw 'Python signature check failed'}
python -m pip install --only-binary=:all: --target .build/python/Lib/site-packages --python-version 3.13 --no-compile -r requirements.txt
if ($LASTEXITCODE) {throw 'Runtime dependency installation failed'}
Set-Content .build/python/python313._pth -Value @('python313.zip','.','Lib/site-packages','../../engine') -Encoding ascii
npm.cmd ci --ignore-scripts
if ($LASTEXITCODE) {throw 'npm install failed'}
node node_modules/electron/install.js
if ($LASTEXITCODE) {throw 'Electron installation failed'}
.build/python/python.exe engine/browser_worker.py --self-test
if ($LASTEXITCODE) {throw 'Worker startup failed'}
