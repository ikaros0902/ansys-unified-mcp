# Zero-token WinForms launcher template (ASCII only, no third-party framework).
# Calls the deterministic CLI; never contacts an LLM.
# Right-click -> "Run with PowerShell".

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$PythonExe = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) { $PythonExe = "python" }
$WorkflowName = "box-array"

$form = New-Object System.Windows.Forms.Form
$form.Text = "Deterministic Launcher (zero token)"
$form.Size = New-Object System.Drawing.Size(520, 520)
$form.StartPosition = "CenterScreen"

function Add-Label($text, $y) {
    $l = New-Object System.Windows.Forms.Label
    $l.Text = $text; $l.Location = New-Object System.Drawing.Point(10, $y)
    $l.Size = New-Object System.Drawing.Size(130, 20)
    $form.Controls.Add($l)
}
function Add-Box($y, $default) {
    $t = New-Object System.Windows.Forms.TextBox
    $t.Text = $default; $t.Location = New-Object System.Drawing.Point(150, $y)
    $t.Size = New-Object System.Drawing.Size(120, 20)
    $form.Controls.Add($t)
    return $t
}

Add-Label "ANSYS version" 15
$cbVersion = New-Object System.Windows.Forms.ComboBox
$cbVersion.DropDownStyle = "DropDownList"
[void]$cbVersion.Items.AddRange(@("2024 R1", "2024 R2", "2025 R1", "2025 R2", "2026 R1"))
$cbVersion.SelectedIndex = 0
$cbVersion.Location = New-Object System.Drawing.Point(150, 12)
$cbVersion.Size = New-Object System.Drawing.Size(120, 22)
$form.Controls.Add($cbVersion)

Add-Label "M (rows)" 45;      $tbM = Add-Box 42 "3"
Add-Label "N (columns)" 75;   $tbN = Add-Box 72 "3"
Add-Label "Box size X (mm)" 105; $tbSX = Add-Box 102 "10"
Add-Label "Box size Y (mm)" 135; $tbSY = Add-Box 132 "10"
Add-Label "Pitch X (mm)" 165; $tbPX = Add-Box 162 "15"
Add-Label "Pitch Y (mm)" 195; $tbPY = Add-Box 192 "15"

$lblPreview = New-Object System.Windows.Forms.Label
$lblPreview.Location = New-Object System.Drawing.Point(10, 225)
$lblPreview.Size = New-Object System.Drawing.Size(480, 22)
$form.Controls.Add($lblPreview)

$btnRun = New-Object System.Windows.Forms.Button
$btnRun.Text = "Run"
$btnRun.Location = New-Object System.Drawing.Point(10, 255)
$btnRun.Size = New-Object System.Drawing.Size(90, 28)
$form.Controls.Add($btnRun)

$logBox = New-Object System.Windows.Forms.TextBox
$logBox.Multiline = $true; $logBox.ReadOnly = $true; $logBox.ScrollBars = "Vertical"
$logBox.Location = New-Object System.Drawing.Point(10, 295)
$logBox.Size = New-Object System.Drawing.Size(480, 170)
$form.Controls.Add($logBox)

function Write-Log($msg) {
    $logBox.AppendText(("[{0}] {1}`r`n" -f (Get-Date -Format "HH:mm:ss"), $msg))
}

# Returns hashtable of validated values, or $null with a message in $script:ValidationError.
function Get-ValidatedParams {
    $script:ValidationError = ""
    $ints = @{}
    foreach ($pair in @(@("M", $tbM), @("N", $tbN))) {
        $v = 0
        if (-not [int]::TryParse($pair[1].Text, [ref]$v) -or $v -le 0) {
            $script:ValidationError = "$($pair[0]) must be an integer > 0"
            return $null
        }
        $ints[$pair[0]] = $v
    }
    $nums = @{}
    foreach ($pair in @(@("size_x", $tbSX), @("size_y", $tbSY), @("pitch_x", $tbPX), @("pitch_y", $tbPY))) {
        $d = 0.0
        if (-not [double]::TryParse($pair[1].Text, [System.Globalization.NumberStyles]::Float,
                [System.Globalization.CultureInfo]::InvariantCulture, [ref]$d) -or $d -le 0) {
            $script:ValidationError = "$($pair[0]) must be a number > 0"
            return $null
        }
        $nums[$pair[0]] = $d
    }
    return @{ M = $ints["M"]; N = $ints["N"]; size_x = $nums["size_x"]; size_y = $nums["size_y"];
              pitch_x = $nums["pitch_x"]; pitch_y = $nums["pitch_y"] }
}

function Update-Preview {
    $p = Get-ValidatedParams
    if ($null -eq $p) {
        $lblPreview.Text = "Invalid: $script:ValidationError"
        $btnRun.Enabled = $false
        return
    }
    $count = $p.M * $p.N
    $ex = ($p.M - 1) * $p.pitch_x + $p.size_x
    $ey = ($p.N - 1) * $p.pitch_y + $p.size_y
    $lblPreview.Text = "Total $count boxes, extent $ex x $ey mm"
    $btnRun.Enabled = $true
}
foreach ($tb in @($tbM, $tbN, $tbSX, $tbSY, $tbPX, $tbPY)) { $tb.Add_TextChanged({ Update-Preview }) }

$btnRun.Add_Click({
    $p = Get-ValidatedParams
    if ($null -eq $p) { Write-Log "Validation failed: $script:ValidationError"; return }
    $p["ansys_version"] = $cbVersion.SelectedItem
    $paramsFile = Join-Path $env:TEMP ("params_" + [guid]::NewGuid().ToString("N") + ".json")
    $outFile = [System.IO.Path]::ChangeExtension($paramsFile, ".out.txt")
    $p | ConvertTo-Json | Set-Content -Path $paramsFile -Encoding ASCII
    $argList = "-m ansys_unified_mcp.cli --json run-deterministic --workflow $WorkflowName --params-json `"$paramsFile`""
    Write-Log "Run: $PythonExe $argList"
    $proc = Start-Process -FilePath $PythonExe -ArgumentList $argList -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput $outFile
    if (Test-Path $outFile) { Get-Content $outFile | ForEach-Object { Write-Log $_ } }
    Write-Log "Exit code: $($proc.ExitCode)"
    Remove-Item $paramsFile, $outFile -ErrorAction SilentlyContinue
})

Update-Preview
[void]$form.ShowDialog()
