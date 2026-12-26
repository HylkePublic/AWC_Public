# InstallGpuClockTask.ps1 - ONE-TIME setup for the GPU clock lock helper.
# MUST run elevated: approve the UAC prompt (or right-click -> Run as administrator).
# Registers the scheduled task "AIWorkflowCenter GPU Clock Lock" which runs
# tools\GpuClockLock.ps1 with highest privileges ONLY when the app triggers it
# on demand (schtasks /run). No trigger is registered - it never runs by itself.
# The default permissions already let the principal user trigger the task
# unelevated (verified 2026-12-26), so the app never needs to run as
# administrator (drag-and-drop keeps working).

$ErrorActionPreference = 'Stop'

$RepoRoot   = 'C:\DEV\Custom Programs\AI Workflow Center'
$ScriptPath = Join-Path $RepoRoot 'tools\GpuClockLock.ps1'
$TaskName   = 'AIWorkflowCenter GPU Clock Lock'
$LogPath    = Join-Path $env:TEMP 'InstallGpuClockTask.log'

function Write-Log([string]$Message) {
    $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Write-Host $line
    Add-Content -Path $LogPath -Value $line
}

try {
    Remove-Item $LogPath -Force -ErrorAction SilentlyContinue
    Write-Log '--- install starting ---'

    if (-not (Test-Path $ScriptPath)) { throw "Helper script not found: $ScriptPath" }

    $identity = [System.Security.Principal.WindowsIdentity]::GetCurrent()
    Write-Log ('installing as: ' + $identity.Name)

    $action = New-ScheduledTaskAction -Execute 'powershell.exe' `
        -Argument ('-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{0}"' -f $ScriptPath)
    $principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Highest

    # Deliberately no trigger: the task only ever runs on demand.
    Register-ScheduledTask -TaskName $TaskName -Action $action -Principal $principal -Force | Out-Null
    Write-Log 'task registered'

    Write-Log 'INSTALL OK'
}
catch {
    Write-Log ('INSTALL FAILED: ' + $_.Exception.Message)
    exit 1
}
