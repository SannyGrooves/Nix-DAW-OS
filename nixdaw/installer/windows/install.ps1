# Install or update ISO DAW Builder on Windows 11 (or Windows 10, version 2004 and newer).
# Everything runs as the current user. Only installing WSL itself asks for administrator rights.
param(
    [string]$System,          # name of a Linux system in WSL; default: Ubuntu
    [switch]$Yes,             # no questions, except those of WSL and Linux
    [switch]$NoDesktop,       # no icon on the desktop
    [switch]$WindowsOnly,     # only the Windows part, after an update inside Linux (menu.ps1 uses this)
    [switch]$LoadOnly         # for the tests: define the functions and stop
)
. (Join-Path $PSScriptRoot 'common.ps1')
$script:AssumeYes = [bool]$Yes

function Test-Computer {
    param([int]$Build, [bool]$Is64Bit, [string]$Processor, [double]$FreeGB, [double]$MemoryGB, [bool]$Update)
    $problems = @(); $notes = @()
    if (-not $Is64Bit -or $Processor -eq 'ARM64') { $problems += 'A 64-bit Intel or AMD computer is needed.' }
    if ($Build -lt 19041) { $problems += 'Windows 10 version 2004 or newer is needed.' }
    # The first build is the large one. A full disk must not keep an update away.
    if ($FreeGB -lt 30 -and $Update) { $notes += "Only $([math]::Floor($FreeGB)) GB is free on the system drive. Use Maintain > Clean up in the builder before the next export." }
    elseif ($FreeGB -lt 30) { $problems += "Only $([math]::Floor($FreeGB)) GB is free on the system drive. The builder needs at least 30." }
    elseif ($FreeGB -lt 60) { $notes += "$([math]::Floor($FreeGB)) GB is free on the system drive. That is enough to start; 60 is comfortable." }
    if ($MemoryGB -lt 7.5) { $notes += 'With less than 8 GB of memory, use the quick test or no test before an export.' }
    [pscustomobject]@{ Problems = $problems; Notes = $notes }
}

function Get-ComputerFacts {
    $os = Get-CimInstance Win32_OperatingSystem
    $drive = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$($env:SystemDrive)'"
    @{ Build = [int]$os.BuildNumber; Is64Bit = [Environment]::Is64BitOperatingSystem; Processor = $env:PROCESSOR_ARCHITECTURE
       FreeGB = $drive.FreeSpace / 1GB; MemoryGB = $os.TotalVisibleMemorySize / 1MB
       Update = (Test-Path $ConfigFile) }
}

function Install-Wsl {
    Write-Host ''
    Write-Host 'The builder runs in Linux inside Windows (WSL), which Microsoft provides. It is not set up yet.'
    if (-not (Confirm-Step 'Install WSL with Ubuntu now? Windows asks for administrator rights')) { return $false }
    Start-Process wsl.exe -ArgumentList '--install', '--distribution', 'Ubuntu' -Verb RunAs -Wait
    Write-Host ''
    Write-Host 'Next:'
    Write-Host '  1. Restart the PC if Windows asks for it.'
    Write-Host '  2. Open Ubuntu from the Start menu once, and choose a user name and password.'
    Write-Host '  3. Run this installer again.'
    $true
}

# In Linux: find the folder as Linux sees it, then run the installer from a copy with Linux line endings.
$LinuxInstall = @'
set -e
source=$(wslpath -a "$(echo "$1" | base64 -d)")
script=$(mktemp)
tr -d '\r' < "$source/installer/linux/install.sh" > "$script"
status=0
bash "$script" --source "$source" || status=$?
rm -f "$script"
exit $status
'@

function New-Shortcut {
    param([string]$Path, [string]$Script, [string]$Description = 'Edit DAW-OS and export a bootable ISO')
    $shell = New-Object -ComObject WScript.Shell
    $link = $shell.CreateShortcut($Path)
    $link.TargetPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $link.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$Script`""
    $link.WorkingDirectory = $AppFolder
    $link.IconLocation = Join-Path $AppFolder 'builder.ico'
    $link.Description = $Description
    $link.Save()
}

function Install-Windows {
    param([string]$Name, [string]$Version)
    New-Item -ItemType Directory -Force $AppFolder | Out-Null
    foreach ($file in $WindowsFiles) { Copy-Item (Join-Path $PSScriptRoot $file) $AppFolder -Force }
    # The menu needs these when the builder in Linux is not complete.
    foreach ($file in $LinuxFiles) { Copy-Item (Join-Path $PSScriptRoot "../linux/$file") $AppFolder -Force }
    @{ System = $Name; Version = $Version } | ConvertTo-Json | Set-Content $ConfigFile -Encoding UTF8
    $start = Join-Path $AppFolder 'start.ps1'
    New-Shortcut (Join-Path ([Environment]::GetFolderPath('Programs')) "$AppName.lnk") $start
    New-Shortcut (Join-Path ([Environment]::GetFolderPath('Programs')) "$MenuName.lnk") (Join-Path $AppFolder 'menu.ps1') 'Repair, update or clean up ISO DAW Builder'
    if (-not $NoDesktop) { New-Shortcut (Join-Path ([Environment]::GetFolderPath('Desktop')) "$AppName.lnk") $start }

    # The entry under Settings > Apps.
    $entry = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$AppName"
    New-Item $entry -Force | Out-Null
    $uninstall = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $AppFolder 'uninstall.ps1')`""
    foreach ($pair in @{ DisplayName = $AppName; DisplayVersion = $Version; Publisher = 'DAW-OS'; UninstallString = $uninstall
                         DisplayIcon = (Join-Path $AppFolder 'builder.ico'); InstallLocation = $AppFolder }.GetEnumerator()) {
        Set-ItemProperty $entry -Name $pair.Key -Value $pair.Value
    }
    Set-ItemProperty $entry -Name NoModify -Value 1 -Type DWord
    Set-ItemProperty $entry -Name NoRepair -Value 1 -Type DWord
}

function Invoke-Install {
    $source = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
    $version = (Get-Content (Join-Path $source 'VERSION') -Raw).Trim()
    Write-Host "$AppName $version" -ForegroundColor Cyan

    $facts = Get-ComputerFacts
    $check = Test-Computer @facts
    $check.Notes | ForEach-Object { Write-Host "Note: $_" -ForegroundColor Yellow }
    if ($check.Problems) { $check.Problems | ForEach-Object { Write-Host $_ -ForegroundColor Red }; return 1 }

    $systems = Get-LinuxSystems
    $chosen = Select-LinuxSystem $systems $System
    if (-not $chosen) {
        if ($System) { Write-Host "There is no Linux system called $System in WSL." -ForegroundColor Red; return 1 }
        if ($systems) {
            Write-Host "Your Linux system uses WSL 1. Change it with: wsl --set-version $($systems[0].Name) 2" -ForegroundColor Red
            return 1
        }
        if (Install-Wsl) { return 0 } else { Write-Host 'Nothing was changed.'; return 1 }
    }
    if ($chosen.Version -ne 2) {
        Write-Host "$($chosen.Name) uses WSL 1. Change it with: wsl --set-version $($chosen.Name) 2" -ForegroundColor Red
        return 1
    }

    Write-Host "Installing in $($chosen.Name). It may ask for your Linux password."
    # Forward slashes: wsl.exe treats a backslash as the start of a special character.
    Invoke-Linux $chosen.Name $LinuxInstall @($source.Replace('\', '/')) | Out-Host
    if ($script:WslExit -ne 0) { Write-Host 'The Linux part did not finish. The message above says why.' -ForegroundColor Red; return 1 }

    Install-Windows $chosen.Name $version
    Write-Host ''
    Write-Host "$AppName is ready. It is in the Start menu." -ForegroundColor Green
    if (Confirm-Step 'Start it now?') { Start-Process powershell.exe -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $AppFolder 'start.ps1')`"" }
    0
}

if ($WindowsOnly) {
    Install-Windows $System (Get-Content (Join-Path $PSScriptRoot '../../VERSION') -Raw).Trim()
    exit 0
}
if (-not $LoadOnly) {
    try { $code = Invoke-Install | Select-Object -Last 1 }
    catch { Write-Host "Stopped: $($_.Exception.Message)" -ForegroundColor Red; $code = 1 }
    exit $code
}
