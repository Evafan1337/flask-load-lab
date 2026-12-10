[CmdletBinding()]
param(
    [ValidateSet('smoke', 'stability', 'maxperf')][string]$Profile = 'smoke',
    [int]$StabilityRampUpSeconds,
    [int]$StabilityDurationSeconds,
    [double]$Coefficient,
    [double]$StabilityCoefficient,
    [int]$MaxperfRampUpSeconds,
    [int]$MaxperfStepSeconds,
    [int]$MaxperfSteps,
    [double]$MaxperfMaxProfile,
    [string]$Plan,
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
$runnerArgs = @((Join-Path $PSScriptRoot 'run_profile.py'), $Profile)
if ($Plan) { $runnerArgs += @('--plan', $Plan) }
if ($PSBoundParameters.ContainsKey('StabilityRampUpSeconds')) { $runnerArgs += @('--stability-ramp-up', $StabilityRampUpSeconds.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($PSBoundParameters.ContainsKey('StabilityDurationSeconds')) { $runnerArgs += @('--stability-duration', $StabilityDurationSeconds.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($PSBoundParameters.ContainsKey('Coefficient')) { $runnerArgs += @('--coefficient', $Coefficient.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($PSBoundParameters.ContainsKey('StabilityCoefficient')) { $runnerArgs += @('--coefficient', $StabilityCoefficient.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($PSBoundParameters.ContainsKey('MaxperfRampUpSeconds')) { $runnerArgs += @('--maxperf-ramp-up', $MaxperfRampUpSeconds.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($PSBoundParameters.ContainsKey('MaxperfStepSeconds')) { $runnerArgs += @('--maxperf-step-seconds', $MaxperfStepSeconds.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($PSBoundParameters.ContainsKey('MaxperfSteps')) { $runnerArgs += @('--maxperf-steps', $MaxperfSteps.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($PSBoundParameters.ContainsKey('MaxperfMaxProfile')) { $runnerArgs += @('--maxperf-max-profile', $MaxperfMaxProfile.ToString([Globalization.CultureInfo]::InvariantCulture)) }
if ($JMeter) { $runnerArgs += @('--jmeter', $JMeter) }
if ($OutputDir) { $runnerArgs += @('--output-dir', $OutputDir) }
if ($ServerHost) { $runnerArgs += @('--host', $ServerHost) }
if ($PSBoundParameters.ContainsKey('ServerPort')) { $runnerArgs += @('--port', $ServerPort.ToString([Globalization.CultureInfo]::InvariantCulture)) }
$env:PYTHONUTF8 = '1'
& $python @prefix @runnerArgs
exit $LASTEXITCODE
