# Shared by install.ps1, start.ps1 and uninstall.ps1. Works in Windows PowerShell 5.1 and in 7.
$ErrorActionPreference = 'Stop'
$env:WSL_UTF8 = '1'   # otherwise wsl.exe answers in UTF-16

$AppName = 'ISO DAW Builder'
$LocalData = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { [IO.Path]::GetTempPath() }
$AppFolder = Join-Path (Join-Path $LocalData 'Programs') $AppName
$MenuName = "$AppName Maintenance"
$WindowsFiles = 'common.ps1', 'start.ps1', 'menu.ps1', 'uninstall.ps1', 'builder.ico'
$LinuxFiles = 'get.sh', 'clean.py', 'check.sh'
$ConfigFile = Join-Path $AppFolder 'config.json'

# The only place that starts wsl.exe, so that the tests can put something else here.
function Invoke-Wsl {
    param([string[]]$Arguments)
    & wsl.exe @Arguments
    $script:WslExit = $LASTEXITCODE
}

function Test-WslPresent {
    [bool](Get-Command wsl.exe -ErrorAction SilentlyContinue)
}

# Installed Linux systems, as objects with Name, Version (1 or 2) and Default.
function Get-LinuxSystems {
    if (-not (Test-WslPresent)) { return @() }
    $ErrorActionPreference = 'Continue'   # in 5.1 a hidden message on stderr would stop the script
    $lines = @(Invoke-Wsl @('--list', '--verbose') 2>$null)
    if ($script:WslExit -ne 0) { return @() }
    $found = foreach ($line in $lines) {
        $clean = ($line -replace "`0", '').TrimEnd()
        # "* Ubuntu   Running   2". The heading has no number at the end, in any language.
        if ($clean -match '^(?<mark>[ *])\s*(?<name>\S+)\s+.*\s(?<version>[12])$') {
            [pscustomobject]@{ Name = $Matches['name']; Version = [int]$Matches['version']; Default = ($Matches['mark'] -eq '*') }
        }
    }
    @($found | Where-Object { $_.Name -notmatch '^(docker-desktop|rancher-desktop|podman-)' })
}

# Ubuntu first, then the default system. Version 2 only: version 1 cannot run the builder.
function Select-LinuxSystem {
    param([object[]]$Systems, [string]$Wanted)
    if ($Wanted) { return $Systems | Where-Object { $_.Name -eq $Wanted } | Select-Object -First 1 }
    $usable = @($Systems | Where-Object { $_.Version -eq 2 })
    $choice = $usable | Where-Object { $_.Name -like 'Ubuntu*' } | Select-Object -First 1
    if (-not $choice) { $choice = $usable | Where-Object { $_.Default } | Select-Object -First 1 }
    $choice
}

# Run a script in Linux. Values go in as arguments, so spaces and quotes in them are safe.
function Invoke-Linux {
    param([string]$System, [string]$Script, [string[]]$Values = @())
    # Windows PowerShell 5.1 loses double quotes in arguments, so the script travels as plain
    # letters, and the command that unpacks it has no quotes either: "IFS=" and "set -f" keep
    # bash from splitting or expanding it.
    $packed = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("set +f; unset IFS`n" + $Script.Replace("`r", '')))
    $all = @('--distribution', $System, '--exec', 'bash', '-c', "set -f; IFS=; eval `$(echo $packed | base64 -d)", 'builder')
    foreach ($value in $Values) { $all += [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($value)) }
    Invoke-Wsl $all
}

function Get-Config {
    if (-not (Test-Path $ConfigFile)) { throw "$AppName is not installed. Run the installer first." }
    Get-Content $ConfigFile -Raw | ConvertFrom-Json
}

function Confirm-Step {
    param([string]$Question)
    if ($script:AssumeYes) { return $true }
    (Read-Host "$Question [y/N]") -match '^[yYjJ]'
}
