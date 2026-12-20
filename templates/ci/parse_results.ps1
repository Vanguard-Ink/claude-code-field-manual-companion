$python = $env:CCFM_PYTHON
if (-not $python) { $python = 'python' }
$script = Join-Path $PSScriptRoot 'parse_results.py'
if ($MyInvocation.ExpectingInput) {
    $input | & $python $script @args
} else {
    & $python $script @args
}
exit $LASTEXITCODE
