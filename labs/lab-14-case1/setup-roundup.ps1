$python = $env:CCFM_PYTHON
if (-not $python) { $python = 'python' }
& $python (Join-Path $PSScriptRoot 'prepare_roundup.py') --clone @args
exit $LASTEXITCODE

