$script = Join-Path $PSScriptRoot 'check_probe.py'
$python = $env:CCFM_PYTHON
if (-not $python) { $python = 'python' }
& $python $script @args
exit $LASTEXITCODE
