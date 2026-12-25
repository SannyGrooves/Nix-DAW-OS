# The maintenance menu of ISO DAW Builder: install or repair, update, delete temporary files.
# Runs from the unpacked download and from the Start menu, also when the builder does not start.
param([switch]$LoadOnly)
. (Join-Path $PSScriptRoot 'common.ps1')

# $1 is the folder with get.sh, clean.py and check.sh, as Windows sees it. They run from a copy with
# Linux line endings. A builder that is complete updates itself, so that it can check its own state.
$LinuxTools = @'
set -e
# Straight to the window, so that a question never comes before the lines it is about.
if { : >/dev/tty; } 2>/dev/null; then exec </dev/tty >/dev/tty 2>&1; fi
from=$(wslpath -a "$(echo "$1" | base64 -d)")
task=$(echo "$2" | base64 -d)
target="$HOME/iso-daw-builder"
# Not in /tmp, which can be the place that is full.
mkdir -p "$HOME/.cache"
tools=$(mktemp -d "$HOME/.cache/iso-daw-builder-tools.XXXXXX")
trap 'rm -rf "$tools"' EXIT
for file in get.sh clean.py check.sh; do tr -d '\r' < "$from/$file" > "$tools/$file"; done
case "$task" in
  update)
    if [ -f "$target/tools/studio/studio.py" ] && [ -f "$target/installer/linux/update.sh" ]; then
      bash "$target/installer/linux/update.sh"
    else
      bash "$tools/get.sh" --target "$target"
    fi ;;
  clean)
    command -v python3 >/dev/null || { echo "Python is needed for this. Choose Install or repair first." >&2; exit 1; }
    python3 "$tools/clean.py" --target "$target" ;;
  check) bash "$tools/check.sh" || true ;;
esac
'@
$LinuxFolder = 'wslpath -w "$HOME/iso-daw-builder"'
$LinuxVersion = '[ -d "$HOME/iso-daw-builder" ] || exit 0; cat "$HOME/iso-daw-builder/VERSION" 2>/dev/null; [ -f "$HOME/iso-daw-builder/tools/studio/studio.py" ] || echo incomplete'

function Get-ToolFolder {
    # In the Start menu's copy the Linux files are beside this one, in the download in their own folder.
    if (Test-Path (Join-Path $PSScriptRoot 'clean.py')) { return $PSScriptRoot }
    (Resolve-Path (Join-Path $PSScriptRoot '../linux')).ProviderPath
}

# A download holds a version to install. The Start menu's copy does not.
function Get-Package {
    $version = Join-Path $PSScriptRoot '../../VERSION'
    if ((Test-Path (Join-Path $PSScriptRoot 'install.ps1')) -and (Test-Path $version)) { (Get-Content $version -Raw).Trim() }
}

# The Linux system of the builder, or the one that the installer would choose.
function Get-System {
    try { $name = (Get-Config).System } catch { $name = '' }
    $chosen = Select-LinuxSystem (Get-LinuxSystems) $name
    if ($chosen) { $chosen.Name }
}

function Get-InstalledVersion {
    param([string]$System)
    $ErrorActionPreference = 'Continue'   # in 5.1 a hidden message on stderr would stop the script
    $lines = @(Invoke-Linux $System $LinuxVersion 2>$null)
    if ($lines -contains 'incomplete') { 'not complete, choose 1; your settings stay' }
    elseif ($lines) { "version $($lines[0])" }
}

# The exit code of a tool in Linux.
function Invoke-Tool {
    param([string]$System, [string]$Task)
    Invoke-Linux $System $LinuxTools @((Get-ToolFolder).Replace('\', '/'), $Task) | Out-Host
    $script:WslExit
}

function Invoke-Script {
    param([string]$File, [string[]]$Options = @())
    # Not through the pipeline: that would hold back questions, which have no line end.
    $all = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$File`"") + @($Options | ForEach-Object { "`"$_`"" })
    (Start-Process powershell.exe -ArgumentList $all -NoNewWindow -Wait -PassThru).ExitCode
}

function Invoke-Update {
    param([string]$System)
    $code = Invoke-Tool $System 'update'
    if ($code -ne 0) { return $code }
    # The new version also has a Windows part: this menu, the start script and the shortcuts.
    $folder = (@(Invoke-Linux $System $LinuxFolder) -join '').Trim()
    if ($folder -notmatch '^\\\\wsl(\.localhost|\$)\\') { Write-Host 'The Windows part was not updated.' -ForegroundColor Yellow; return 1 }
    $options = @('-System', $System, '-WindowsOnly')
    if (-not (Test-Path (Join-Path ([Environment]::GetFolderPath('Desktop')) "$AppName.lnk"))) { $options += '-NoDesktop' }
    Invoke-Script "$folder\installer\windows\install.ps1" $options
}

# One choice. Returns its exit code, or nothing for a wrong number.
function Invoke-Choice {
    param([string]$Choice, [string]$System, [string]$Package)
    if ($Choice -eq '1' -and $Package) { return Invoke-Script (Join-Path $PSScriptRoot 'install.ps1') }
    if ($Choice -in '1', '2', '3', '4', '5' -and -not $System) {
        Write-Host 'There is no Linux system for the builder yet. Download the builder and choose 1 there.' -ForegroundColor Yellow
        return 0
    }
    switch ($Choice) {
        '1' { Invoke-Update $System }
        '2' { Invoke-Update $System }
        '3' { Invoke-Tool $System 'clean' }
        '4' { Invoke-Tool $System 'check' }
        '5' {
            $start = Join-Path $AppFolder 'start.ps1'
            if (Test-Path $start) { Start-Process powershell.exe -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$start`"" }
            else { Write-Host 'The builder is not installed. Choose 1 first.' -ForegroundColor Yellow }
            0
        }
        default { Write-Host 'Type a number from the list.' }
    }
}

function Invoke-Menu {
    $Host.UI.RawUI.WindowTitle = $MenuName
    $package = Get-Package
    while ($true) {
        $system = Get-System
        $installed = if ($system) { Get-InstalledVersion $system }
        Write-Host ''
        Write-Host "${AppName}: maintenance" -ForegroundColor Cyan
        Write-Host "Installed: $(if ($installed) { $installed } else { 'not yet' })"
        Write-Host ''
        Write-Host "  1  Install or repair$(if ($package) { " (version $package)" })"
        Write-Host '  2  Update from GitHub'
        Write-Host '  3  Delete temporary and unused files'
        Write-Host '  4  Check this computer'
        Write-Host '  5  Start the builder'
        Write-Host '  0  Close'
        $choice = (Read-Host 'Your choice').Trim()
        if ($choice -in '0', 'q') { return }
        try { $code = Invoke-Choice $choice $system $package | Select-Object -Last 1 }
        catch { Write-Host $_.Exception.Message -ForegroundColor Red; $code = 1 }
        if ($code) { Write-Host 'That did not finish. The lines above say why. Is the disk full? Then choose 3 first.' -ForegroundColor Yellow }
    }
}

if (-not $LoadOnly) { Invoke-Menu }
