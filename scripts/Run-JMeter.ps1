[CmdletBinding()]
param(
    [string]$Profile,
    [ValidateRange(0, 86400)][int]$DurationSeconds = 0,
    [double]$LoadMultiplier = 0,
    [ValidateRange(0, 1000)][int]$Threads = 0,
    [string]$JMeter,
    [string]$OutputDir,
    [string]$ServerHost,
    [int]$ServerPort = 0
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$prefix = @()
if (-not (Test-Path -LiteralPath $python)) {
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) { $python = $launcher.Source; $prefix = @('-3') }
    else {
        $command = Get-Command python.exe -ErrorAction SilentlyContinue
        if (-not $command) { throw 'Python 3 is required. Run Setup-Windows.ps1 or install Python 3.' }
        $python = $command.Source
    }
}
$runnerArgs = @((Join-Path $PSScriptRoot 'run_profile.py'))
if ($Profile) { $runnerArgs += $Profile }
if ($PSBoundParameters.ContainsKey('DurationSeconds')) { $runnerArgs += @('--duration', $DurationSeconds.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($PSBoundParameters.ContainsKey('LoadMultiplier')) { $runnerArgs += @('--multiplier', $LoadMultiplier.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($PSBoundParameters.ContainsKey('Threads')) { $runnerArgs += @('--threads', $Threads.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($JMeter) { $runnerArgs += @('--jmeter', $JMeter) }
if ($OutputDir) { $runnerArgs += @('--output-dir', $OutputDir) }
if ($ServerHost) { $runnerArgs += @('--host', $ServerHost) }
if ($PSBoundParameters.ContainsKey('ServerPort')) { $runnerArgs += @('--port', $ServerPort.ToString([Globalization.CultureInfo]::InvariantCulture)) }
$env:PYTHONUTF8 = '1'
& $python @prefix @runnerArgs
exit $LASTEXITCODE
