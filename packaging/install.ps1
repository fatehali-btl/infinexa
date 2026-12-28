# Installs AutoPilot Studio Next for the current user. No administrator rights are needed.
#   .\install.ps1                install, or update an earlier version
#   .\install.ps1 -Rollback      go back to the version before the last update
#   .\install.ps1 -Uninstall     remove the program; your automations and keys stay
param(
    [switch]$Uninstall,
    [switch]$Rollback,
    [string]$Target = (Join-Path $env:LOCALAPPDATA 'Programs\AutoPilotStudioNext'),
    [string]$Shortcuts = [Environment]::GetFolderPath('Programs')
)
$ErrorActionPreference = 'Stop'
$name = 'AutoPilotStudioNext.exe'
$source = $PSScriptRoot
$previous = "$Target-previous"
$link = Join-Path $Shortcuts 'AutoPilot Studio Next.lnk'

function Stop-Studio {
    $program = Join-Path $Target $name
    if (-not (Test-Path $program)) { return }
    $ended = Start-Process $program '--quit' -PassThru -Wait
    if ($ended.ExitCode) { throw 'AutoPilot Studio Next is still running. Quit it under Settings, System, and try again.' }
}

# A virus scanner may still read files that were copied a moment ago. Windows refuses to move them until it is done.
function Move-Program([string]$From, [string]$To) {
    for ($n = 1; ; $n++) {
        try { Move-Item $From $To; return }
        catch { if ($n -ge 60) { throw } ; Start-Sleep -Milliseconds 500 }
    }
}

# Only a folder that this script made is ever deleted. The program goes last: a folder of which something is still held stays recognisable for the next try.
function Remove-Program([string]$Folder) {
    if (-not (Test-Path $Folder)) { return }
    if (-not (Test-Path (Join-Path $Folder $name))) { throw "$Folder does not contain AutoPilot Studio Next, so it was left alone." }
    for ($n = 1; ; $n++) {
        try {
            Get-ChildItem -LiteralPath $Folder -Force | Where-Object Name -ne $name | Remove-Item -Recurse -Force -Confirm:$false
            Remove-Item -LiteralPath $Folder -Recurse -Force -Confirm:$false
            return
        }
        catch { if ($n -ge 60 -or -not (Test-Path (Join-Path $Folder $name))) { throw } ; Start-Sleep -Milliseconds 500 }
    }
}

if ($Uninstall) {
    Stop-Studio
    Remove-Program $Target
    Remove-Program $previous
    if (Test-Path $link) { Remove-Item $link -Force -Confirm:$false }
    # Another copy may start with Windows. Only the entry of this one is removed.
    $run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
    $entry = (Get-ItemProperty $run -Name 'AutoPilotStudioNext' -ErrorAction SilentlyContinue).AutoPilotStudioNext
    if ($entry -and $entry.Contains((Join-Path $Target $name))) { Remove-ItemProperty $run 'AutoPilotStudioNext' }
    Write-Host 'Removed. Your data are still in' (Join-Path $env:LOCALAPPDATA 'AutoPilotStudioNext')
    exit 0
}
if ($Rollback) {
    if (-not (Test-Path (Join-Path $previous $name))) { throw 'There is no earlier version to go back to.' }
    Stop-Studio
    $aside = "$Target-aside"
    Move-Program $Target $aside
    try { Move-Program $previous $Target } catch { Move-Program $aside $Target; throw }
    Move-Program $aside $previous
    Write-Host 'The earlier version is back. Data that a newer version has changed can be opened only by the newer one.'
    exit 0
}
if (-not (Test-Path (Join-Path $source $name))) { throw 'Run this script from the folder of the program.' }
Stop-Studio
$fresh = "$Target-new"
Remove-Program $fresh
Copy-Item $source $fresh -Recurse
$list = Join-Path $fresh 'FILES.txt'
if (Test-Path $list) {
    foreach ($line in Get-Content -LiteralPath $list -Encoding UTF8) {
        $size, $file = $line -split "`t", 2
        $copy = Join-Path $fresh $file
        if (-not (Test-Path -LiteralPath $copy) -or (Get-Item -LiteralPath $copy -Force).Length -ne [long]$size) {
            Remove-Program $fresh
            throw "The program is not complete ($file). Nothing was changed. Get the folder again and run the installation again."
        }
    }
}
if (Test-Path $Target) {
    Remove-Program $previous
    Move-Program $Target $previous
}
try { Move-Program $fresh $Target }
catch {
    # The version before goes on working.
    if (Test-Path $previous) { Move-Program $previous $Target }
    throw
}
$shell = New-Object -ComObject WScript.Shell
$made = $shell.CreateShortcut($link)
$made.TargetPath = Join-Path $Target $name
$made.WorkingDirectory = $Target
$made.Save()
Write-Host 'Installed in' $Target
exit 0
