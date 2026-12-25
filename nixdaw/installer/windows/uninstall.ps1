# Remove ISO DAW Builder. WSL, Ubuntu, Nix and your exported ISO files stay.
param([switch]$LoadOnly)
. (Join-Path $PSScriptRoot 'common.ps1')

$LinuxRemove = 'folder="$HOME/iso-daw-builder"; [ -d "$folder" ] || exit 0; exec bash "$folder/installer/linux/uninstall.sh" --yes $(echo "$1" | base64 -d)'

function Remove-WindowsPart {
    foreach ($place in 'Programs', 'Desktop') {
        foreach ($name in $AppName, $MenuName) {
            $link = Join-Path ([Environment]::GetFolderPath($place)) "$name.lnk"
            if (Test-Path $link) { Remove-Item $link }
        }
    }
    $entry = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$AppName"
    if (Test-Path $entry) { Remove-Item $entry }
    # Only the files the installer put there.
    foreach ($file in $WindowsFiles + $LinuxFiles + 'config.json') {
        $path = Join-Path $AppFolder $file
        if (Test-Path $path) { Remove-Item $path }
    }
    if ((Test-Path $AppFolder) -and -not (Get-ChildItem $AppFolder -Force)) { Remove-Item $AppFolder }
}

function Invoke-Uninstall {
    $config = Get-Config
    if (-not (Confirm-Step "Remove $AppName?")) { Write-Host 'Nothing was removed.'; return }
    $option = ''
    if (Confirm-Step 'Also delete your settings, pictures, added programs and history?') { $option = '--everything' }
    Invoke-Linux $config.System $LinuxRemove @($option) | Out-Host
    if ($script:WslExit -ne 0) { throw 'The Linux part could not be removed, so the rest was left in place too.' }
    Remove-WindowsPart
    Write-Host "$AppName is removed. WSL, Ubuntu and Nix are still there." -ForegroundColor Green
}

if (-not $LoadOnly) {
    try { Invoke-Uninstall } catch { Write-Host "Stopped: $($_.Exception.Message)" -ForegroundColor Red }
    Read-Host 'Press Enter to close' | Out-Null
}
