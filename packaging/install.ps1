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
$aside = "$Target-aside"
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

# Two builds may have the same version. Builds from before this file existed count as another one.
function Get-Build([string]$Folder) {
    $file = Join-Path $Folder 'BUILD.txt'
    if (Test-Path -LiteralPath $file) { (Get-Content -LiteralPath $file -TotalCount 1).Trim() }
}

# An update or a way back that was cut off, for example by a power failure, left a complete program aside.
function Restore-Order {
    if (-not (Test-Path (Join-Path $aside $name)) -and -not (Test-Path (Join-Path $aside $earlierName))) { return }
    if (-not (Test-Path $Target)) { Move-Program $aside $Target; return }
    $build = Get-Build $aside
    if ($build -and $build -eq (Get-Build $Target)) { Remove-Program $aside; return }
    Remove-Program $previous
    Move-Program $aside $previous
}

if ($Uninstall) {
    Stop-Program (Join-Path $Target $name)
    Remove-Program $Target
    Remove-Program $previous
    Remove-Program $aside
    Remove-Program "$Target-new"
    Remove-Traces
    Write-Output "Removed. Your data are still in $(Join-Path $env:LOCALAPPDATA $brand.storage)"
    exit 0
}
if ($Rollback) {
    Restore-Order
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
    Move-Program $Target $aside
    try { Move-Program $previous $Target } catch { Move-Program $aside $Target; throw }
    Move-Program $aside $previous
    # The newer program knows how to give the earlier one data that it can open. Builds from before this file existed knew version 5.
    $file = Join-Path $Target 'DATA.txt'
    $data = if (Test-Path -LiteralPath $file) { (Get-Content -LiteralPath $file -TotalCount 1).Trim() } else { '5' }
    if (Test-Path -LiteralPath (Join-Path $previous 'DATA.txt')) {
        $made = Start-Process (Join-Path $previous $name) "--data-for $data" -PassThru -Wait
        if ($made.ExitCode) {
            Move-Program $Target $aside
            Move-Program $previous $Target
            Move-Program $aside $previous
            throw "The data could not be brought back, so nothing was changed. The reason is in way-back.txt in the folder of your data."
        }
    }
    Add-Entry
    Write-Output 'The earlier version is back. If the newer one had converted your data, they are now as they were before the update, your automations are paused, and the newer data are kept in the folder backups.'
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
Restore-Order
$replaced = ''
if (Test-Path $Target) { $replaced = $Target }
elseif (Test-Path (Join-Path $Earlier $earlierName)) { $replaced = $Earlier }
$build = Get-Build $source
$same = $replaced -eq $Target -and $build -and $build -eq (Get-Build $Target)
try { if ($replaced) { Move-Program $replaced $aside } } catch { Remove-Program $fresh; throw }
try { Move-Program $fresh $Target }
catch {
    # The version before goes on working.
    if ($replaced) { Move-Program $aside $replaced }
    Remove-Program $fresh
    throw
}
# Only now is the way back to the version before that given up. Installing the same build again keeps it.
if ($same) { Remove-Program $aside }
elseif ($replaced) {
    Remove-Program $previous
    Move-Program $aside $previous
}
Add-Shortcut $link (Join-Path $Target $name)
if ($replaced -eq $Earlier -and (Test-Path $earlierLink)) { Remove-Item $earlierLink -Force -Confirm:$false }
Add-Entry
Write-Output "$($brand.name) is installed in $Target. Open it from the Start menu."
exit 0
