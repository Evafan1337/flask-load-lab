[CmdletBinding()]
param(
    [ValidateSet('smoke', 'stability', 'maxperf')][string]$Profile = 'smoke',
    [string]$Plan,
    [string]$JMeter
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
$runnerArgs = @((Join-Path $PSScriptRoot 'run_profile.py'), $Profile, '--gui')
if ($Plan) { $runnerArgs += @('--plan', $Plan) }
if ($JMeter) { $runnerArgs += @('--jmeter', $JMeter) }
$env:PYTHONUTF8 = '1'
& $python @prefix @runnerArgs
exit $LASTEXITCODE
