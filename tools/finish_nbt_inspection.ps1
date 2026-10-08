param(
    [Parameter(Mandatory=$true)][int]$ExtractorProcessId,
    [Parameter(Mandatory=$true)][string]$ExtractorStartTime,
    [Parameter(Mandatory=$true)][string]$PythonPath
)
$ErrorActionPreference = 'Stop'
$workspace = Split-Path -Parent $PSScriptRoot
$inputRoot = Join-Path $workspace 'build\psdzdata-id6-007-051-002-7zip\psdzdata\swe\swfl'
$inspectRoot = Join-Path $workspace 'build\nbt-id6-original-inspection'
$deadline = (Get-Date).AddHours(3)
while ($true) {
    $extractor = Get-Process -Id $ExtractorProcessId -ErrorAction SilentlyContinue
    if (-not $extractor) { break }
    if ($extractor.ProcessName -ne '7za' -or $extractor.StartTime.ToUniversalTime().ToString('o') -ne $ExtractorStartTime) {
        throw 'Extractor identity changed; refusing automatic continuation'
    }
    if ((Get-Date) -gt $deadline) { throw 'Extraction still running after 3 hours; inspect manually' }
    Start-Sleep -Seconds 10
}
foreach ($component in @('2719', '2720')) {
    $stem = "swfl_0000$component"
    $binPath = Join-Path $inputRoot "$stem.bin.007_051_002"
    $xmlPath = Join-Path $inputRoot "$stem.xml.007_051_002"
    if (-not (Test-Path -LiteralPath $binPath) -or -not (Test-Path -LiteralPath $xmlPath)) {
        throw "Missing extracted pair: $component"
    }
    if ((Get-Item -LiteralPath $xmlPath).Length -ne 3601) { throw 'XML entry size mismatch' }
    & $PythonPath (Join-Path $PSScriptRoot 'inspect_nbt_swe.py') $binPath $xmlPath (Join-Path $inspectRoot $component)
    if ($LASTEXITCODE -ne 0) { throw "Inspection failed: $component" }
}
Write-Output 'NBT_INPUT_INSPECTION_DONE_NOT_UI_COMPLETE'
