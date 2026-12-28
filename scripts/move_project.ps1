# Gives the folder of this project its new name, D:\Utilities\Infinexa. Run it once, when nothing uses the folder any more:
#   powershell -ExecutionPolicy Bypass -File D:\Utilities\AutoPilotStudioNext\scripts\move_project.ps1
# Before that, close VS Code, terminals and assistants that have the folder open, and quit the program that runs from its dist folder.
# The folder is renamed as a whole: Git history, changes, staged files, scratch files and builds stay as they are. Nothing is deleted except
# the Python environment, which contains its own address and is made again from the lock file. That needs the internet or the cache of pip.
param(
    [string]$From = (Split-Path $PSScriptRoot),
    [string]$To = (Join-Path (Split-Path (Split-Path $PSScriptRoot)) 'Infinexa'),
    [switch]$SkipEnvironment
)
$ErrorActionPreference = 'Stop'
$From = (Resolve-Path -LiteralPath $From).Path.TrimEnd('\')
if (-not (Test-Path -LiteralPath (Join-Path $From 'src\infinexa\brand.json'))) { throw "$From is not this project. Nothing was changed." }
if (Test-Path -LiteralPath $To) { throw "$To exists already. Nothing was changed." }
$users = Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.ExecutablePath -and $_.ExecutablePath.StartsWith("$From\", 'OrdinalIgnoreCase') }
if ($users) {
    $users | ForEach-Object { Write-Host "Still running: $($_.Name) ($($_.ProcessId)) $($_.ExecutablePath)" }
    throw 'Quit these programs first. Nothing was changed.'
}
$before = git -C $From status --porcelain | Out-String
$head = git -C $From rev-parse HEAD
# A terminal in the folder would keep it in use.
Set-Location -LiteralPath (Split-Path $From)
[Environment]::CurrentDirectory = Split-Path $From
try { [IO.Directory]::Move($From, $To) }
catch { throw "The folder is still in use, probably by an editor or a terminal. Close it and run this again. Nothing was changed. ($($_.Exception.InnerException.Message))" }
if ((git -C $To rev-parse HEAD) -ne $head -or (git -C $To status --porcelain | Out-String) -ne $before) {
    throw "Git shows another state in $To than before. Nothing was deleted. Look at it with: git -C $To status"
}
Write-Host "Renamed to $To. Git shows the same history and changes as before."
if (-not $SkipEnvironment) {
    $venv = Join-Path $To '.venv'
    if (Test-Path -LiteralPath (Join-Path $venv 'pyvenv.cfg')) { Remove-Item -LiteralPath $venv -Recurse -Force -Confirm:$false }
    & (Join-Path $To 'dev.ps1') install
    Write-Host 'Ready. Check it with: .\dev.ps1 test'
}
