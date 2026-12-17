<#
.SYNOPSIS
    Build an offline wheelhouse directory for air-gapped ANSYS Unified MCP deployment.
.DESCRIPTION
    Exports locked dependencies via `uv export` (from uv.lock) and downloads
    wheels into an offline wheelhouse directory using `pip download`, along with
    a SHA-256 manifest.json for integrity verification.
.PARAMETER InstallProfile
    Dependency profile to include: minimal, standard (default), or all.
.PARAMETER OutputDir
    Target wheelhouse directory. Defaults to <RepoRoot>\wheelhouse.
.PARAMETER IncludeDev
    Include dev dependencies (pytest, ruff).
.PARAMETER SkipProjectWheel
    Skip building the local ansys-unified-mcp wheel into the wheelhouse.
#>
param(
    [ValidateSet("minimal", "standard", "all")][string]$InstallProfile = "standard",
    [string]$OutputDir = "",
    [switch]$IncludeDev,
    [switch]$SkipProjectWheel
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$RepoRoot = Split-Path -Parent (Split-Path -Parent $ScriptDir)

if (-not $OutputDir) {
    $OutputDir = Join-Path $RepoRoot "wheelhouse"
}
if (-not (Test-Path $OutputDir)) {
    New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
}
$ResolvedOutputDir = (Resolve-Path $OutputDir).Path

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  ANSYS Unified MCP - Build Wheelhouse" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "Repo Root : $RepoRoot" -ForegroundColor DarkGray
Write-Host "Output Dir: $ResolvedOutputDir" -ForegroundColor DarkGray
Write-Host "Profile   : $InstallProfile (IncludeDev=$IncludeDev)" -ForegroundColor DarkGray
Write-Host ""

$pythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
$reqFile = Join-Path $ResolvedOutputDir "requirements-wheelhouse.txt"

if ($uvCmd) {
    Write-Host "[1/3] Exporting locked dependencies via uv..." -ForegroundColor Cyan
    $uvArgs = @("export", "--frozen", "--no-hashes", "--no-emit-project", "--output-file", $reqFile)
    if ($InstallProfile -ne "minimal") {
        $uvArgs += @("--extra", $InstallProfile)
    }
    if ($IncludeDev) {
        $uvArgs += @("--extra", "dev")
    }
    Push-Location $RepoRoot
    try {
        & uv @uvArgs
        if ($LASTEXITCODE -ne 0) {
            throw "uv export failed with exit code $LASTEXITCODE"
        }
    } finally {
        Pop-Location
    }
} else {
    Write-Host "[1/3] uv not found; falling back to pip requirement spec..." -ForegroundColor Yellow
    $spec = if ($InstallProfile -eq "minimal") { $RepoRoot } else { "${RepoRoot}[$InstallProfile]" }
    Set-Content -Path $reqFile -Value $spec -Encoding UTF8
}

Write-Host "[2/3] Downloading wheels into $ResolvedOutputDir..." -ForegroundColor Cyan
& $pythonExe -m pip download -r $reqFile -d $ResolvedOutputDir
if ($LASTEXITCODE -ne 0) {
    Write-Host "pip download failed; attempting pip wheel fallback..." -ForegroundColor Yellow
    & $pythonExe -m pip wheel -r $reqFile -w $ResolvedOutputDir
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to download or build wheels into $ResolvedOutputDir"
    }
}

if (-not $SkipProjectWheel) {
    Write-Host "Building local ansys-unified-mcp wheel (--no-deps)..." -ForegroundColor DarkCyan
    & $pythonExe -m pip wheel --no-deps --no-build-isolation -w $ResolvedOutputDir $RepoRoot
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Warning: Could not build local project wheel (editable install -e . can still be used)." -ForegroundColor Yellow
    }
}

Write-Host "[3/3] Generating SHA-256 manifest.json..." -ForegroundColor Cyan
$wheelFiles = Get-ChildItem -Path $ResolvedOutputDir -File | Where-Object {
    $_.Extension -in @(".whl", ".gz", ".zip")
} | Sort-Object Name

$entries = @()
foreach ($file in $wheelFiles) {
    $hash = (Get-FileHash -Path $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $entries += [ordered]@{
        file       = $file.Name
        size_bytes = $file.Length
        sha256     = $hash
    }
}

$manifest = [ordered]@{
    generated_at = (Get-Date).ToUniversalTime().ToString("o")
    profile      = $InstallProfile
    include_dev  = [bool]$IncludeDev
    count        = $entries.Count
    packages     = $entries
}
$manifestPath = Join-Path $ResolvedOutputDir "manifest.json"
$manifest | ConvertTo-Json -Depth 4 | Set-Content -Path $manifestPath -Encoding UTF8

Write-Host ""
Write-Host "Wheelhouse ready: $($entries.Count) archive(s) in $ResolvedOutputDir" -ForegroundColor Green
Write-Host "Manifest written: $manifestPath" -ForegroundColor Green
