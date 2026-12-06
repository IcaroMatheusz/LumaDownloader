$ErrorActionPreference = 'Stop'
# PowerShell 7 runners can pass a PSModulePath without Windows PowerShell modules
# to this 5.1 child process. Restore the host's built-in module directory.
$env:PSModulePath = (Join-Path $PSHOME 'Modules') + ';' + $env:PSModulePath
$ProgressPreference = 'SilentlyContinue'
$Root = Split-Path $PSScriptRoot -Parent
$Cache = Join-Path $Root '.tools/downloads'
$Vendor = Join-Path $Root 'vendor'
New-Item -ItemType Directory -Force $Cache, $Vendor | Out-Null
function Fetch-Verified($Url, $File, $Hash) {
    if (-not (Test-Path $File)) {
        curl.exe --fail --location --retry 3 --output $File $Url
        if ($LASTEXITCODE -ne 0) { throw "Download failed: $Url" }
    }
    if ((Get-FileHash $File -Algorithm SHA256).Hash -ne $Hash) { throw "SHA256 mismatch: $File" }
}
Fetch-Verified 'https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-essentials_build.zip' "$Cache/ffmpeg.zip" 'B9BBBB3ACECE000CBEEC994F856649354E52C773807841E78908374B24D658FD'
Fetch-Verified 'https://github.com/denoland/deno/releases/download/v2.9.8/deno-x86_64-pc-windows-msvc.zip' "$Cache/deno.zip" 'CBA84B26E0DF5AE7F74FC66B86A95B866872A86292EBD84FA1E959927EDD93BF'
Expand-Archive "$Cache/ffmpeg.zip" "$Cache/ffmpeg" -Force
Expand-Archive "$Cache/deno.zip" "$Cache/deno" -Force
$FfmpegRoot = "$Cache/ffmpeg/ffmpeg-9.1-essentials_build"
Copy-Item "$FfmpegRoot/bin/ffmpeg.exe", "$FfmpegRoot/bin/ffprobe.exe", "$Cache/deno/deno.exe" $Vendor -Force
Copy-Item "$FfmpegRoot/LICENSE" "$Vendor/FFmpeg-LICENSE.txt" -Force
Copy-Item "$FfmpegRoot/README.txt" "$Vendor/FFmpeg-README.txt" -Force
curl.exe --fail --location --retry 3 --output "$Vendor/Deno-LICENSE.md" 'https://raw.githubusercontent.com/denoland/deno/v2.9.8/LICENSE.md'
if ($LASTEXITCODE -ne 0) { throw 'Deno license download failed' }
@{
    ffmpeg = '9.1 essentials (Gyan)'; deno = '2.9.8'; architecture = 'x64'
    ffmpegSource = 'https://github.com/GyanD/codexffmpeg/releases/tag/9.1'
    denoSource = 'https://github.com/denoland/deno/tree/v2.9.8'
} | ConvertTo-Json | Set-Content "$Vendor/versions.json" -Encoding UTF8
