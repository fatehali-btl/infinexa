# The one way to install, start, test and build: .\dev.ps1 install | start | services | build-web | test [mode] [-Live] | rules | build
# Modes of test: all (default), unit, integration, ui, package, interactive. Nothing of it appears on your desktop.
param(
    [Parameter(Mandatory, Position = 0)][ValidateSet('install', 'start', 'services', 'build-web', 'test', 'rules', 'build')][string]$Task,
    [Parameter(Position = 1)][ValidateSet('all', 'unit', 'integration', 'ui', 'package', 'interactive')][string]$Mode = 'all',
    [switch]$Live
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE) { throw "$Program ended with code $LASTEXITCODE." }
}

function Invoke-Web([string[]]$Arguments) {
    Push-Location web
    try { Invoke-Checked 'npm.cmd' $Arguments } finally { Pop-Location }
}

if ($Task -ne 'install' -and -not (Test-Path $python)) { throw 'Run .\dev.ps1 install first.' }
$env:PYTHONPATH = Join-Path $PSScriptRoot 'src'
switch ($Task) {
    'install' {
        if (-not (Test-Path $python)) { Invoke-Checked 'py' @('-3.12', '-m', 'venv', '.venv') }
        Invoke-Checked $python @('-m', 'pip', 'install', '--require-hashes', '-r', 'requirements\dev.txt')
        Invoke-Web @('ci', '--no-fund', '--no-audit')
        Invoke-Web @('run', 'build')
    }
    'start' { Invoke-Checked $python @('-m', 'infinexa') }
    'services' {
        if (-not (Test-Path '.runtime\n8n\node_modules\n8n')) { Invoke-Checked $python @('scripts\dev_n8n.py', 'install') }
        Invoke-Checked $python @('scripts\dev_n8n.py', 'run')
    }
    'build-web' { Invoke-Web @('run', 'build') }
    'test' {
        $more = @($Mode)
        if ($Live) { $more += '--live' }
        Invoke-Checked $python (@('scripts\check.py') + $more)
    }
    'rules' { Invoke-Checked $python @('scripts\rules.py', 'for', 'changed') }
    'build' { Invoke-Checked $python @('scripts\package.py') }
}
