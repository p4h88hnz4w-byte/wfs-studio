# Build the portable Windows x64 app; nothing is uploaded.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $root
try {
    $python = '.\.venv\Scripts\python.exe'
    $catalog = '.\native\wfs-catalog\build\wfs-catalog.exe'
    $catalogNotices = '.\native\wfs-catalog\build\licenses'
    if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
        throw 'Create the Windows virtual environment and install .[pack] first (see README.md).'
    }
    if (!(Test-Path -LiteralPath $catalog -PathType Leaf) -or !(Test-Path -LiteralPath $catalogNotices -PathType Container)) {
        throw 'Build wfs-catalog.exe in MSYS2 UCRT64 first (see README.md).'
    }
    & $python -c "import sys, sysconfig; sys.exit(sysconfig.get_platform() != 'win-amd64')"
    if ($LASTEXITCODE -ne 0) { throw 'Use a 64-bit x86 Python interpreter.' }

    & $python -m PyInstaller --noconfirm --clean --onedir --windowed `
        --name 'WFS Studio' --paths src `
        --distpath dist --workpath build/pyinstaller-windows --specpath build `
        --add-data "$(Join-Path $root 'src/wfs_studio/assets/menu.opus'):." `
        src/wfs_studio/__main__.py
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed (exit code $LASTEXITCODE)." }

    $bundle = 'dist\WFS Studio'
    Copy-Item -LiteralPath $catalog -Destination $bundle
    $licenses = Join-Path $bundle 'licenses'
    New-Item -ItemType Directory -Path $licenses -Force | Out-Null
    Copy-Item -Path 'packaging\licenses\*' -Destination $licenses
    Copy-Item -Path "$catalogNotices\*" -Destination $licenses
    Copy-Item -LiteralPath 'LICENSE' -Destination $licenses
    Copy-Item -LiteralPath 'third_party\wfs-tools\LICENSE' -Destination (Join-Path $licenses 'wfs-tools-LICENSE')
    Copy-Item -LiteralPath 'third_party\wfs-tools\wfslib\LICENSE' -Destination (Join-Path $licenses 'wfslib-LICENSE')
    Write-Output "Built $root\$bundle\WFS Studio.exe (keep the whole folder together)."
} finally {
    Pop-Location
}
