$script = Join-Path $PSScriptRoot 'pre_skill_shell_guard.py'
$python = $env:CCFM_PYTHON
if (-not $python) { $python = 'python' }
$OutputEncoding = [Text.UTF8Encoding]::new($false)
$env:PYTHONIOENCODING = 'utf-8'
if ($MyInvocation.ExpectingInput) {
    $input | & $python $script @args
} elseif ([Console]::IsInputRedirected) {
    [Console]::In.ReadToEnd() | & $python $script @args
} else {
    & $python $script @args
}
exit $LASTEXITCODE
