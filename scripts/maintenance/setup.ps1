<#
.SYNOPSIS
    ANSYS Unified MCP Server Setup Script.
.DESCRIPTION
    Sets up the Python virtual environment, installs dependencies (via uv or pip,
    supporting offline wheelhouse and air-gapped uv sync --offline --frozen),
    detects ANSYS installations, configures .env, deploys the Workbench ACT plugin,
    and optionally configures SpaceClaim ProgramData AddIn or repo-root mcp_config.json.
.PARAMETER AnsysVersion
    Explicit ANSYS version (e.g. 251, 242). Auto-detected if omitted.
.PARAMETER InstallProfile
    Dependency profile: standard (default), all, or minimal.
.PARAMETER OfflineWheelDir
    Path to a pre-built offline wheelhouse directory for air-gapped installation.
.PARAMETER Offline
    Run uv sync in --offline --frozen mode without network access.
.PARAMETER ConfigureSpaceClaimAddin
    Explicitly write SpaceClaim ApiServerAddIn.Manifest.xml into ProgramData.
.PARAMETER GenerateMcpConfig
    Explicitly generate mcp_config.json in the repository root.
#>
param(
    [string]$AnsysVersion = "",
    [ValidateSet("standard", "all", "minimal")][string]$InstallProfile = "standard",
    [Alias("OfflineWheelhouse")][string]$OfflineWheelDir = "",
    [switch]$Offline,
    [switch]$ConfigureSpaceClaimAddin,
    [switch]$GenerateMcpConfig
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$RepoRoot = Split-Path -Parent (Split-Path -Parent $ScriptDir)

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  ANSYS Unified MCP Server v3.0 Setup" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "Target Repository: $RepoRoot" -ForegroundColor DarkGray
Write-Host ""

# 1. Check Python & uv
Write-Host "[1/7] Checking Python and uv environment..."
$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
$pythonExe = "python"
try {
    $pythonVer = & $pythonExe --version 2>&1
    Write-Host "Found Python: $pythonVer" -ForegroundColor Green
} catch {
    if (-not $uvCmd) {
        Write-Host "ERROR: Neither Python nor uv found. Ensure Python >= 3.12 or uv is installed and in PATH." -ForegroundColor Red
        exit 1
    }
    Write-Host "System python not in PATH; will rely on uv-managed Python." -ForegroundColor Yellow
}
if ($uvCmd) {
    $uvVer = & uv --version 2>&1
    Write-Host "Found uv: $uvVer" -ForegroundColor Green
}

# 2. Virtualenv & Dependencies
Write-Host "[2/7] Setting up virtual environment..."
$venvDir = Join-Path $RepoRoot ".venv"
$pipExe = Join-Path $venvDir "Scripts\pip.exe"
$pythonVenvExe = Join-Path $venvDir "Scripts\python.exe"
$installTarget = if ($InstallProfile -eq "minimal") { $RepoRoot } else { "${RepoRoot}[$InstallProfile]" }

if ($OfflineWheelDir) {
    if (-Not (Test-Path $OfflineWheelDir)) {
        Write-Host "ERROR: OfflineWheelDir not found: $OfflineWheelDir" -ForegroundColor Red
        exit 1
    }
    $resolvedWheelDir = (Resolve-Path $OfflineWheelDir).Path
    Write-Host "Installing dependencies offline from wheelhouse: $resolvedWheelDir (Profile: $InstallProfile)..." -ForegroundColor Cyan

    if (-Not (Test-Path $venvDir)) {
        Write-Host "Creating virtual environment (.venv)..."
        if ($uvCmd) {
            & uv venv $venvDir
        } else {
            & $pythonExe -m venv $venvDir
        }
    }

    if ($uvCmd) {
        & uv pip install --python $pythonVenvExe --offline --no-index --find-links $resolvedWheelDir --no-build-isolation -e $installTarget
        if ($LASTEXITCODE -ne 0) {
            Write-Host "uv offline install failed; falling back to pip --no-index..." -ForegroundColor Yellow
            & $pipExe install --no-index --find-links $resolvedWheelDir --no-build-isolation -e $installTarget
            if ($LASTEXITCODE -ne 0) {
                throw "pip offline install failed with exit code $LASTEXITCODE"
            }
        }
    } else {
        & $pipExe install --no-index --find-links $resolvedWheelDir --no-build-isolation -e $installTarget
        if ($LASTEXITCODE -ne 0) {
            throw "pip offline install failed with exit code $LASTEXITCODE"
        }
    }
} elseif ($uvCmd) {
    Write-Host "Installing dependencies via uv sync (Profile: $InstallProfile, Offline=$Offline)..." -ForegroundColor Cyan
    $uvSyncArgs = @("sync", "--frozen")
    if ($Offline) {
        $uvSyncArgs += "--offline"
    }
    if ($InstallProfile -ne "minimal") {
        $uvSyncArgs += @("--extra", $InstallProfile)
    }
    Push-Location $RepoRoot
    try {
        & uv @uvSyncArgs
        if ($LASTEXITCODE -ne 0) {
            throw "uv sync failed with exit code $LASTEXITCODE"
        }
    } finally {
        Pop-Location
    }
} else {
    if (-Not (Test-Path $venvDir)) {
        Write-Host "Creating virtual environment (.venv)..."
        & $pythonExe -m venv $venvDir
    }
    Write-Host "Installing dependencies via pip (Profile: $InstallProfile)..."
    & $pythonVenvExe -m pip install --upgrade pip setuptools wheel
    if ($InstallProfile -eq "minimal") {
        & $pipExe install -e $RepoRoot
        if ($LASTEXITCODE -ne 0) {
            throw "pip install failed with exit code $LASTEXITCODE"
        }
    } else {
        Write-Host "Installing package with extra [$InstallProfile]..."
        & $pipExe install -e $installTarget
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Warning: Optional profile '$InstallProfile' failed (exit code $LASTEXITCODE). Falling back to base install..." -ForegroundColor Yellow
            & $pipExe install -e $RepoRoot
            if ($LASTEXITCODE -ne 0) {
                throw "pip base install fallback failed with exit code $LASTEXITCODE"
            }
        }
    }
}

# 3. Detect ANSYS
Write-Host "[3/7] Detecting ANSYS installations..."
$ansysVersions = @()

# Source 1: Check .env file if present
$envFile = Join-Path $RepoRoot ".env"
if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        if ($_ -match "^\s*ANSYS_VERSION\s*=\s*(\d+)") {
            $ver = $matches[1]
            if ($ver -notin $ansysVersions) {
                $ansysVersions += $ver
                Write-Host "Found ANSYS version from .env: v$ver" -ForegroundColor Green
            }
        }
    }
}

# Source 2: Check AWP_ROOT<ver> environment variables
Get-ChildItem env:AWP_ROOT* -ErrorAction SilentlyContinue | ForEach-Object {
    if ($_.Name -match "^AWP_ROOT(\d+)$") {
        $ver = $matches[1]
        if ($ver -notin $ansysVersions) {
            $ansysVersions += $ver
            Write-Host "Found ANSYS version from environment ($($_.Name)): v$ver" -ForegroundColor Green
        }
    }
}

# Source 3: Check Registry HKLM:\SOFTWARE\ANSYS, Inc.\ANSYS
$registryPath = "HKLM:\SOFTWARE\ANSYS, Inc.\ANSYS"
if (Test-Path $registryPath) {
    $keys = Get-ChildItem -Path $registryPath -ErrorAction SilentlyContinue
    foreach ($key in $keys) {
        $ver = $key.PSChildName
        if ($ver -match "^\d+$" -and $ver -notin $ansysVersions) {
            $ansysVersions += $ver
            Write-Host "Found ANSYS version from registry: v$ver" -ForegroundColor Green
        }
    }
}

# Source 4: Check Registry HKLM:\SOFTWARE\ANSYS, Inc.\v*
$registryParent = "HKLM:\SOFTWARE\ANSYS, Inc."
if (Test-Path $registryParent) {
    $keys = Get-ChildItem -Path $registryParent -ErrorAction SilentlyContinue
    foreach ($key in $keys) {
        if ($key.PSChildName -match "^v(\d+)$") {
            $ver = $matches[1]
            if ($ver -notin $ansysVersions) {
                $ansysVersions += $ver
                Write-Host "Found ANSYS version from registry subkey: v$ver" -ForegroundColor Green
            }
        }
    }
}

# Source 5: Check filesystem standard locations
foreach ($base in @("C:\Program Files\ANSYS Inc", "D:\ANSYS Inc", "E:\ANSYS Inc")) {
    if (Test-Path $base) {
        Get-ChildItem -Path $base -Directory -ErrorAction SilentlyContinue | ForEach-Object {
            if ($_.Name -match "^v(\d+)$") {
                $ver = $matches[1]
                if ($ver -notin $ansysVersions) {
                    $ansysVersions += $ver
                    Write-Host "Found ANSYS version from filesystem: v$ver" -ForegroundColor Green
                }
            }
        }
    }
}

# Sort versions numerically descending (e.g. 261, 252, 251, 242)
$ansysVersions = $ansysVersions | Sort-Object { [int]$_ } -Descending

if ($AnsysVersion -and ($AnsysVersion.TrimStart('v') -in $ansysVersions)) {
    $primaryVersion = $AnsysVersion.TrimStart('v')
} elseif ($ansysVersions.Count -gt 0) {
    $primaryVersion = $ansysVersions[0]
} else {
    Write-Host "Warning: No ANSYS installation detected. Fallback default to v251." -ForegroundColor Yellow
    $ansysVersions = @("251")
    $primaryVersion = "251"
}
Write-Host "Primary active ANSYS release: v$primaryVersion (Total detected: $($ansysVersions -join ', '))" -ForegroundColor Cyan

# 4. Generate/Update .env
Write-Host "[4/7] Configuring environment variables (.env)..."
$sharedQueueRoot = Join-Path $env:LOCALAPPDATA "ansys-unified-mcp\queue"
if (-Not (Test-Path $sharedQueueRoot)) {
    New-Item -ItemType Directory -Force -Path (Join-Path $sharedQueueRoot "registry") | Out-Null
}

$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
if (-Not (Test-Path $envFile)) {
    $envExample = Join-Path $RepoRoot ".env.example"
    if (Test-Path $envExample) {
        $envContent = Get-Content $envExample -Raw -Encoding UTF8
        $envContent = $envContent -replace "<YOUR_ANSYS_VERSION_HERE>", $primaryVersion
        $envContent = $envContent -replace "WORKBENCH_MCP_ROOT=.*", "WORKBENCH_MCP_ROOT=$RepoRoot"
        $envContent = $envContent -replace "WORKBENCH_MCP_QUEUE_ROOT=.*", "WORKBENCH_MCP_QUEUE_ROOT=$sharedQueueRoot"
        [System.IO.File]::WriteAllText($envFile, $envContent, $utf8NoBom)
        Write-Host "Created .env configuration with ANSYS_VERSION=$primaryVersion" -ForegroundColor Green
    }
} else {
    $existingEnv = Get-Content $envFile -Raw -Encoding UTF8
    if ($existingEnv -and $existingEnv.Contains("<YOUR_ANSYS_VERSION_HERE>")) {
        $updatedEnv = $existingEnv -replace "<YOUR_ANSYS_VERSION_HERE>", $primaryVersion
        [System.IO.File]::WriteAllText($envFile, $updatedEnv, $utf8NoBom)
        Write-Host "Updated .env placeholder <YOUR_ANSYS_VERSION_HERE> to $primaryVersion" -ForegroundColor Green
    }
}

# 5. Deploy ACT Plugin
Write-Host "[5/7] Deploying ACT Plugin & Hooks..."
$pluginSource = Join-Path $RepoRoot "scripts\deploy\act_plugins"
if (-Not (Test-Path $pluginSource)) {
    $pluginSource = Join-Path $RepoRoot "deploy\act_plugins"
}
foreach ($ver in $ansysVersions) {
    $targetDir = "$env:APPDATA\Ansys\v$ver\ACT\extensions"
    if (-Not (Test-Path $targetDir)) {
        New-Item -ItemType Directory -Force -Path $targetDir | Out-Null
    }
    
    $pluginTarget = Join-Path $targetDir "WorkbenchMCP"
    if (Test-Path $pluginTarget) {
        Remove-Item -Recurse -Force $pluginTarget
    }
    
    Copy-Item -Path $pluginSource -Destination $pluginTarget -Recurse
    Copy-Item -Path (Join-Path $pluginSource "WorkbenchMCP.xml") -Destination $targetDir -Force
    Write-Host "Installed ACT Plugin to: $targetDir" -ForegroundColor Green
}

# 6. Configure SpaceClaim Auto gRPC Startup (opt-in only to avoid modifying ProgramData unexpectedly)
if (-Not $ConfigureSpaceClaimAddin) {
    Write-Host "[6/7] Skipping SpaceClaim ProgramData AddIn write (pass -ConfigureSpaceClaimAddin to enable)." -ForegroundColor DarkGray
} else {
    $currentPrincipal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    $isAdmin = $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-Not $isAdmin) {
        Write-Host "[6/7] WARNING: -ConfigureSpaceClaimAddin requires Administrator privileges to write to $env:ProgramData\SpaceClaim\AddIns." -ForegroundColor Yellow
        Write-Host "       Re-run PowerShell as Administrator with -ConfigureSpaceClaimAddin, or manually copy ApiServerAddIn.Manifest.xml to ProgramData." -ForegroundColor Yellow
    } else {
        Write-Host "[6/7] Configuring SpaceClaim Auto gRPC Startup..."
        $scAddinsPath = "$env:ProgramData\SpaceClaim\AddIns"
        if (-Not (Test-Path $scAddinsPath)) {
            New-Item -ItemType Directory -Force -Path $scAddinsPath | Out-Null
        }

        $installRoot = $null
        $awpRootVar = "AWP_ROOT$primaryVersion"
        $awpRootValue = [Environment]::GetEnvironmentVariable($awpRootVar, "Machine")
        if ($awpRootValue -and (Test-Path $awpRootValue)) {
            $installRoot = $awpRootValue
        } else {
            $regKey = "HKLM:\SOFTWARE\ANSYS, Inc.\ANSYS\$primaryVersion"
            if (Test-Path $regKey) {
                $regInstallDir = (Get-ItemProperty -Path $regKey -ErrorAction SilentlyContinue).InstallDir
                if ($regInstallDir -and (Test-Path $regInstallDir)) {
                    $installRoot = $regInstallDir
                }
            }
        }
        if (-Not $installRoot) {
            foreach ($base in @("C:\Program Files\ANSYS Inc", "D:\ANSYS Inc", "E:\ANSYS Inc")) {
                $candidate = Join-Path $base "v$primaryVersion"
                if (Test-Path $candidate) {
                    $installRoot = $candidate
                    break
                }
            }
        }

        if (-Not $installRoot) {
            Write-Host "WARNING: Could not resolve ANSYS v$primaryVersion install root. Skipping SpaceClaim gRPC config." -ForegroundColor Yellow
        } else {
            $assemblyPath = Join-Path $installRoot "Addins\ApiServer\Presentation.ApiServerAddIn.dll"
            if (-Not (Test-Path $assemblyPath)) {
                Write-Host "WARNING: ApiServer DLL not found at $assemblyPath. Skipping SpaceClaim gRPC config." -ForegroundColor Yellow
            } else {
                $manifestPath = Join-Path $scAddinsPath "ApiServerAddIn.Manifest.xml"
                $manifestContent = @"
<?xml version="1.0" encoding="utf-8" ?>
<!-- Auto-configured by ANSYS Unified MCP Server Setup for v$primaryVersion -->
<AddIns>
  <AddIn name="Discovery Api Server"
         description="Discovery remote API server."
         assembly="$assemblyPath"
         typename="Presentation.ApiServerAddIn.ApiServerAddIn"
         host="SameAppDomain"/>
</AddIns>
"@
                Set-Content -Path $manifestPath -Value $manifestContent -Encoding UTF8
                Write-Host "Configured SpaceClaim auto gRPC (v$primaryVersion) at: $manifestPath" -ForegroundColor Green
            }
        }
    }
}

# 7. Generate MCP Config (opt-in) & Run Doctor
Write-Host "[7/7] Verifying System Health..."
$mcpConfigPath = Join-Path $RepoRoot "mcp_config.json"
if ($GenerateMcpConfig) {
    $configObject = @{
        mcpServers = @{
            "ansys-unified-mcp" = @{
                command = $pythonVenvExe
                args = @("-m", "ansys_unified_mcp")
                cwd = $RepoRoot
                env = @{
                    PYTHONUTF8 = "1"
                }
            }
        }
    }
    $configJson = $configObject | ConvertTo-Json -Depth 5
    Set-Content -Path $mcpConfigPath -Value $configJson -Encoding UTF8
    Write-Host "Generated client config file: $mcpConfigPath" -ForegroundColor Green
} else {
    Write-Host "Skipping mcp_config.json generation in repo root (pass -GenerateMcpConfig to generate)." -ForegroundColor DarkGray
}

Write-Host ""
Write-Host "Running Doctor Diagnostic Check..." -ForegroundColor Cyan
& $pythonVenvExe -m ansys_unified_mcp.tools.connection_tools

Write-Host ""
Write-Host "===========================================" -ForegroundColor Cyan
Write-Host "Setup Completed Successfully!" -ForegroundColor Green
Write-Host "Active Version: v$primaryVersion" -ForegroundColor Green
if ($GenerateMcpConfig) {
    Write-Host "Copy $mcpConfigPath into your Claude/Cursor/Antigravity configuration." -ForegroundColor Green
}
Write-Host "===========================================" -ForegroundColor Cyan
