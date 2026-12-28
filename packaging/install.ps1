# Installs the program for the current user. No administrator rights are needed. Its names come from brand.json.
#   .\install.ps1                install, or update an earlier version
#   .\install.ps1 -Rollback      go back to the version before the last update
#   .\install.ps1 -Uninstall     remove the program; your automations and keys stay
param(
    [switch]$Uninstall,
    [switch]$Rollback,
    [string]$Target,
    [string]$Shortcuts = [Environment]::GetFolderPath('Programs'),
    # Where this program had its place up to version 0.4, under its earlier name, and where Windows lists what can be removed.
    [string]$Earlier = (Join-Path $env:LOCALAPPDATA 'Programs\AutoPilotStudioNext'),
    [string]$Registry = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall'
)
$ErrorActionPreference = 'Stop'
if ($Target) { $Target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Target) }
$source = $PSScriptRoot
$brand = Get-Content -LiteralPath (Join-Path $source '_internal\infinexa\brand.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $Target) { $Target = Join-Path $env:LOCALAPPDATA "Programs\$($brand.executable)" }
$name = "$($brand.executable).exe"
$earlierName = 'AutoPilotStudioNext.exe'
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$previous = "$Target-previous"
$link = Join-Path $Shortcuts "$($brand.name).lnk"
$earlierLink = Join-Path $Shortcuts 'AutoPilot Studio Next.lnk'
$entry = Join-Path $Registry $brand.executable

function Stop-Program([string]$Program) {
    if (-not (Test-Path $Program)) { return }
    $ended = Start-Process $Program '--quit' -PassThru -Wait
    if ($ended.ExitCode) { throw "$([IO.Path]::GetFileNameWithoutExtension($Program)) is still running. Quit it under Settings, System, and try again." }
}

# A virus scanner may still read files that were copied a moment ago. Windows refuses to move them until it is done.
# Not Move-Item: when Windows refuses, it moves file by file, may stop halfway, and puts the rest inside of what is there at the next try.
function Move-Program([string]$From, [string]$To) {
    if ([IO.Path]::GetPathRoot($From) -ne [IO.Path]::GetPathRoot($To)) {
        Remove-Program "$To-copy"
        Copy-Item -LiteralPath $From "$To-copy" -Recurse
        Move-Program "$To-copy" $To
        Remove-Program $From
        return
    }
    for ($n = 1; ; $n++) {
        try { [IO.Directory]::Move($From, $To); return }
        catch { if ($n -ge 60 -or (Test-Path -LiteralPath $To)) { throw } ; Start-Sleep -Milliseconds 500 }
    }
}

# Only a folder that this script made is ever deleted. The program goes last: a folder of which something is still held stays recognisable for the next try.
function Remove-Program([string]$Folder) {
    if (-not (Test-Path $Folder)) { return }
    $program = @($name, $earlierName) | Where-Object { Test-Path (Join-Path $Folder $_) } | Select-Object -First 1
    if (-not $program) { throw "$Folder does not contain $($brand.name), so it was left alone." }
    for ($n = 1; ; $n++) {
        try {
            Get-ChildItem -LiteralPath $Folder -Force | Where-Object Name -ne $program | Remove-Item -Recurse -Force -Confirm:$false
            Remove-Item -LiteralPath $Folder -Recurse -Force -Confirm:$false
            return
        }
        catch { if ($n -ge 60 -or -not (Test-Path (Join-Path $Folder $program))) { throw } ; Start-Sleep -Milliseconds 500 }
    }
}

function Add-Shortcut([string]$Path, [string]$Program) {
    $made = (New-Object -ComObject WScript.Shell).CreateShortcut($Path)
    $made.TargetPath = $Program
    $made.WorkingDirectory = Split-Path $Program
    $made.Save()
}

# What Windows shows under Installed apps.
function Add-Entry {
    $program = Join-Path $Target $name
    $remove = "powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$(Join-Path $Target 'install.ps1')`" -Uninstall -Target `"$Target`""
    New-Item $entry -Force | Out-Null
    $values = @{ DisplayName = $brand.name; DisplayIcon = $program; InstallLocation = $Target; UninstallString = $remove; QuietUninstallString = $remove
        DisplayVersion = (Get-Item $program).VersionInfo.ProductVersion; Publisher = $brand.publisher; URLInfoAbout = $brand.website }
    foreach ($key in $values.Keys) { if ($values[$key]) { Set-ItemProperty $entry $key $values[$key] } }
    Set-ItemProperty $entry NoModify 1 -Type DWord
    Set-ItemProperty $entry NoRepair 1 -Type DWord
}

# Another copy may start with Windows or have a shortcut. Only what belongs to this one is removed.
function Remove-Traces {
    if (Test-Path $link) { Remove-Item $link -Force -Confirm:$false }
    if (Test-Path $entry) { Remove-Item $entry -Recurse -Force -Confirm:$false }
    $starts = (Get-ItemProperty $run -Name $brand.storage -ErrorAction SilentlyContinue).($brand.storage)
    if ($starts -and $starts.Contains((Join-Path $Target $name))) { Remove-ItemProperty $run $brand.storage }
}

if ($Uninstall) {
    Stop-Program (Join-Path $Target $name)
    Remove-Program $Target
    Remove-Program $previous
    Remove-Traces
    Write-Output "Removed. Your data are still in $(Join-Path $env:LOCALAPPDATA $brand.storage)"
    exit 0
}
if ($Rollback) {
    if (Test-Path (Join-Path $previous $earlierName)) {
        if (Test-Path $Earlier) { throw "$Earlier is in the way." }
        Stop-Program (Join-Path $Target $name)
        $starts = (Get-ItemProperty $run -Name $brand.storage -ErrorAction SilentlyContinue).($brand.storage)
        Move-Program $previous $Earlier
        Remove-Program $Target
        Remove-Traces
        if ($starts -and $starts.Contains((Join-Path $Target $name))) { Set-ItemProperty $run 'AutoPilotStudioNext' "`"$(Join-Path $Earlier $earlierName)`" --agent" }
        Add-Shortcut $earlierLink (Join-Path $Earlier $earlierName)
        Write-Output 'AutoPilot Studio Next is back, with its data as they were before the change. Its automations are paused: resume them under Automations.'
        exit 0
    }
    if (-not (Test-Path (Join-Path $previous $name))) { throw 'There is no earlier version to go back to.' }
    Stop-Program (Join-Path $Target $name)
    $aside = "$Target-aside"
    Move-Program $Target $aside
    try { Move-Program $previous $Target } catch { Move-Program $aside $Target; throw }
    Move-Program $aside $previous
    Add-Entry
    Write-Output 'The earlier version is back. Data that a newer version has changed can be opened only by the newer one.'
    exit 0
}
if (-not (Test-Path (Join-Path $source $name))) { throw 'Run this script from the folder of the program.' }
# Checked before anything ends or moves.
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
Stop-Program (Join-Path $Target $name)
Stop-Program (Join-Path $Earlier $earlierName)
$replaced = ''
if (Test-Path $Target) { $replaced = $Target }
elseif (Test-Path (Join-Path $Earlier $earlierName)) { $replaced = $Earlier }
if ($replaced) {
    Remove-Program $previous
    Move-Program $replaced $previous
}
try { Move-Program $fresh $Target }
catch {
    # The version before goes on working.
    if ($replaced) { Move-Program $previous $replaced }
    throw
}
Add-Shortcut $link (Join-Path $Target $name)
if ($replaced -eq $Earlier -and (Test-Path $earlierLink)) { Remove-Item $earlierLink -Force -Confirm:$false }
Add-Entry
Write-Output "$($brand.name) is installed in $Target. Open it from the Start menu."
exit 0
