# Start ISO DAW Builder and open it in the browser. Closing this window stops it.
param([switch]$LoadOnly)
. (Join-Path $PSScriptRoot 'common.ps1')

$LinuxAddress = 'exec "$HOME/iso-daw-builder/installer/linux/start.sh" --address'
$LinuxStart = 'exec "$HOME/iso-daw-builder/installer/linux/start.sh"'

function Get-Address {
    param([string]$System)
    $ErrorActionPreference = 'Continue'   # in 5.1 a hidden message on stderr would stop the script
    $text = (@(Invoke-Linux $System $LinuxAddress 2>$null) -join '').Trim()
    # Open nothing but the builder's own address.
    if ($text -match '^http://127\.0\.0\.1:\d+/\?token=[A-Za-z0-9_-]+$') { $text }
}

function Invoke-Start {
    $config = Get-Config
    $address = Get-Address $config.System
    if ($address) { Start-Process $address; return }

    $Host.UI.RawUI.WindowTitle = $AppName
    Write-Host "Starting $AppName. Keep this window open while you use it; closing it stops a running build." -ForegroundColor Cyan
    # Wait for the address beside the builder, which stays in this window until it ends.
    $wait = Start-Job -ArgumentList $PSScriptRoot, $config.System -ScriptBlock {
        param($folder, $system)
        . (Join-Path $folder 'start.ps1') -LoadOnly
        foreach ($i in 1..60) {
            $found = Get-Address $system
            if ($found) { Start-Process $found; return }
            Start-Sleep -Seconds 1
        }
    }
    try { Invoke-Linux $config.System $LinuxStart | Out-Host }
    finally { Stop-Job $wait -ErrorAction SilentlyContinue; Remove-Job $wait -Force -ErrorAction SilentlyContinue }
    if ($script:WslExit -notin 0, 130) { throw 'The builder ended with an error. The lines above say why.' }
}

if (-not $LoadOnly) {
    try { Invoke-Start }
    catch {
        Write-Host $_.Exception.Message -ForegroundColor Red
        if (Confirm-Step 'Open the maintenance menu, to repair, update or clean up?') { & (Join-Path $PSScriptRoot 'menu.ps1') }
        exit 1
    }
}
