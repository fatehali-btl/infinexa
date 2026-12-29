# The one way to install, start, test and build: .\dev.ps1 install | start | services | build-web | test [mode] [-Live] | rules | build | screenshots [test …]
# Modes of test: all (default), unit, integration, ui, package, interactive. Nothing of it appears on your desktop.
param(
    [Parameter(Mandatory, Position = 0)][ValidateSet('install', 'start', 'services', 'build-web', 'test', 'rules', 'build', 'screenshots')][string]$Task,
    [Parameter(Position = 1, ValueFromRemainingArguments)][string[]]$More = @(),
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
        foreach ($folder in '.venv', 'web\node_modules') {
            if ((Get-Item $folder -Force -ErrorAction SilentlyContinue).LinkType) { throw "$folder is shared with the main checkout. Install there, in a task that runs alone." }
        }
        if (-not (Test-Path $python)) { Invoke-Checked 'py' @('-3.12', '-m', 'venv', '.venv') }
        Invoke-Checked $python @('-m', 'pip', 'install', '--require-hashes', '-r', 'requirements\dev.txt')
        Invoke-Web @('ci', '--no-fund', '--no-audit')
        Invoke-Checked 'git' @('config', 'core.hooksPath', 'scripts/hooks')
        Invoke-Web @('run', 'build')
    }
    'start' { Invoke-Checked $python @('-m', 'infinexa') }
    'services' {
        if (-not (Test-Path '.runtime\n8n\node_modules\n8n')) { Invoke-Checked $python @('scripts\dev_n8n.py', 'install') }
        Invoke-Checked $python @('scripts\dev_n8n.py', 'run')
    }
    'build-web' { Invoke-Web @('run', 'build') }
    'test' {
        if ($Live) { $More += '--live' }
        Invoke-Checked $python (@('scripts\check.py') + $More)
    }
    'rules' { Invoke-Checked $python @('scripts\rules.py', 'for', 'changed') }
    'screenshots' { Invoke-Checked $python (@('scripts\gallery.py') + $More) }
    'build' { Invoke-Checked $python @('scripts\package.py') }
}
