$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPython = Join-Path $Here '.luma-backend-venv\Scripts\python.exe'
if (-not (Test-Path $VenvPython)) {
    python -m venv (Split-Path (Split-Path $VenvPython -Parent) -Parent)
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python 3.12 backend build environment.' }
}
& $VenvPython -m pip install -r (Join-Path $Here 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Could not install Python backend requirements.' }
$Out = Join-Path $Here 'backend-dist'
$Work = Join-Path $Here '.backend-build'
New-Item -ItemType Directory -Force -Path $Out | Out-Null
& $VenvPython -m PyInstaller --noconfirm --clean --onefile --console --name LumaBackend `
    --collect-all yt_dlp --collect-all yt_dlp_ejs `
    --distpath $Out --workpath $Work (Join-Path $Here 'backend_service.py')
if ($LASTEXITCODE -ne 0) { throw 'Python downloader backend build failed.' }
