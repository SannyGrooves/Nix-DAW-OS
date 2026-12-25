# Tests for the Windows installer, with a stand-in for wsl.exe. No WSL and no changes to the PC.
$ErrorActionPreference = 'Stop'
$folder = Split-Path $PSScriptRoot
$script:Failed = 0
function Check($name, $ok) {
    if ($ok) { Write-Host "ok      $name" } else { Write-Host "FAILED  $name" -ForegroundColor Red; $script:Failed++ }
}

foreach ($file in Get-ChildItem $folder -Filter *.ps1) {
    $errors = $null
    [void][Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$null, [ref]$errors)
    Check "$($file.Name) has no syntax errors" (-not $errors)
}

. (Join-Path $folder 'install.ps1') -LoadOnly -Yes
. (Join-Path $folder 'start.ps1') -LoadOnly
. (Join-Path $folder 'uninstall.ps1') -LoadOnly
. (Join-Path $folder 'menu.ps1') -LoadOnly
$script:AssumeYes = $true

$good = @{ Build = 26200; Is64Bit = $true; Processor = 'AMD64'; FreeGB = 84; MemoryGB = 32 }
function Change($key, $value) { $copy = $good.Clone(); $copy[$key] = $value; Test-Computer @copy }
Check 'a good PC has no problems or notes' ((Test-Computer @good).Problems.Count -eq 0 -and (Test-Computer @good).Notes.Count -eq 0)
Check 'an old Windows is refused' ((Change Build 18363).Problems.Count -eq 1)
Check 'an ARM PC is refused' ((Change Processor 'ARM64').Problems.Count -eq 1)
Check 'a full disk is refused' ((Change FreeGB 12).Problems.Count -eq 1)
$update = $good.Clone(); $update.FreeGB = 12; $update.Update = $true
Check 'a full disk does not stop an update' ((Test-Computer @update).Problems.Count -eq 0 -and (Test-Computer @update).Notes.Count -eq 1)
Check 'a fairly full disk gives a note' ((Change FreeGB 45).Notes.Count -eq 1 -and (Change FreeGB 45).Problems.Count -eq 0)
Check 'little memory gives a note' ((Change MemoryGB 6).Notes.Count -eq 1)

# The stand-in
$script:Answer = @(); $script:Exit = 0; $script:Asked = $null
function Test-WslPresent { $true }
function Invoke-Wsl { param([string[]]$Arguments) $script:Asked = $Arguments; $script:WslExit = $script:Exit; $script:Answer }

$script:Answer = '  NAME              STATE           VERSION', '* docker-desktop    Running         2', '  Debian            Stopped         1', '  Ubuntu-24.04      Stopped         2', ''
$systems = @(Get-LinuxSystems)
Check 'reads the list and leaves Docker out' (($systems.Name -join ',') -eq 'Debian,Ubuntu-24.04')
Check 'takes Ubuntu' ((Select-LinuxSystem $systems '').Name -eq 'Ubuntu-24.04')
Check 'takes the one asked for' ((Select-LinuxSystem $systems 'Debian').Version -eq 1)
Check 'an unknown name gives nothing' ($null -eq (Select-LinuxSystem $systems 'Arch'))
$script:Answer = '  NAAM      STATUS     VERSIE', '* Debian    Actief     2'
Check 'a Dutch Windows, Debian as default' ((Select-LinuxSystem @(Get-LinuxSystems) '').Name -eq 'Debian')
$script:Answer = @('* Ubuntu    Stopped    1')
Check 'WSL 1 is not used' ($null -eq (Select-LinuxSystem @(Get-LinuxSystems) ''))
$script:Exit = 1
Check 'no list gives no systems' (@(Get-LinuxSystems).Count -eq 0)
$script:Exit = 0

$script:Answer = 'http://127.0.0.1:8642/?token=abc_DEF-123'
Check 'accepts the address of the builder' ((Get-Address 'Ubuntu') -eq $script:Answer)
foreach ($bad in 'http://evil.example/?token=a', 'calc.exe', 'http://127.0.0.1:1/?token=a&x=$(b)', '') {
    $script:Answer = $bad
    Check "does not open '$bad'" ($null -eq (Get-Address 'Ubuntu'))
}

# What Linux receives. With a real bash the whole way is tried.
$path = "C:/Users/Jan & Piet's/ISO `"DAW`" `$HOME/source"
[void](Invoke-Linux 'Ubuntu' "x='a  b *'`nprintf '%s|%s' `"`$x`" `"`$(echo `"`$1`" | base64 -d)`"" @($path))
Check 'no double quotes for Windows PowerShell 5.1 to lose' (-not (($script:Asked -join '') -match '"'))
Check 'values travel as plain letters' (-not ($script:Asked[-1] -match '[^A-Za-z0-9+/=]'))
if (Get-Command bash -ErrorAction SilentlyContinue) {
    if (-not $IsWindows -and $PSVersionTable.PSVersion.Major -ge 6) {
        $rest = $script:Asked[4..($script:Asked.Count - 1)]
        Check 'the value arrives in Linux unchanged' ((& bash @rest) -eq "a  b *|$path")
        $syntax = foreach ($script in $LinuxInstall, $LinuxRemove, $LinuxStart, $LinuxAddress, $LinuxTools, $LinuxFolder, $LinuxVersion) { $script.Replace("`r", '') | & bash -n; $LASTEXITCODE }
        Check 'the Linux commands have no syntax errors' (-not ($syntax -ne 0))
    }
}

# The menu
Check 'the files for the menu are all there' (-not ($WindowsFiles | Where-Object { -not (Test-Path (Join-Path $folder $_)) }) -and -not ($LinuxFiles | Where-Object { -not (Test-Path (Join-Path $folder "../linux/$_")) }))
Check 'the menu knows the version of the download' ((Get-Package) -match '^\d+\.\d+')
$script:Answer = '1.6.1'
Check 'reads the installed version' ((Get-InstalledVersion 'Ubuntu') -eq 'version 1.6.1')
$script:Answer = '1.6.1', 'incomplete'
Check 'sees a builder that is not complete' ((Get-InstalledVersion 'Ubuntu') -like 'not complete*')
$script:Answer = @()
Check 'sees that there is no builder' (-not (Get-InstalledVersion 'Ubuntu'))
Check 'clean up asks Linux' ((Invoke-Choice '3' 'Ubuntu' '') -eq 0 -and $script:Asked[-1] -eq [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('clean')))
$script:Exit = 1
Check 'a failure is passed on' ((Invoke-Choice '3' 'Ubuntu' '') -eq 1 -and (Invoke-Choice '2' 'Ubuntu' '') -eq 1)
$script:Exit = 0; $script:Asked = $null
Check 'without Linux nothing is started' ((Invoke-Choice '3' '' '') -eq 0 -and $null -eq $script:Asked)
$script:Run = $null
function Invoke-Script { param([string]$File, [string[]]$Options = @()) $script:Run = @($File) + $Options; 0 }
[void](Invoke-Choice '1' '' '1.6.4')
Check 'a download installs itself' ($script:Run[0] -like '*install.ps1' -and $script:Run.Count -eq 1)
$script:Answer = '\\wsl.localhost\Ubuntu\home\me\iso-daw-builder'
[void](Invoke-Choice '2' 'Ubuntu' '1.6.4')
Check 'an update renews the Windows part' ($script:Run[0] -eq '\\wsl.localhost\Ubuntu\home\me\iso-daw-builder\installer\windows\install.ps1' -and $script:Run -contains '-WindowsOnly')
$script:Run = $null; $script:Answer = '\\evil\share'
Check 'runs nothing from another place' ((Invoke-Choice '2' 'Ubuntu' '') -eq 1 -and $null -eq $script:Run)

if ($script:Failed) { Write-Host "$script:Failed failed" -ForegroundColor Red; exit 1 }
Write-Host 'All passed'
exit 0
