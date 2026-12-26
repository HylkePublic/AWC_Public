# GpuClockLock.ps1 - runs inside the scheduled task "AIWorkflowCenter GPU Clock Lock"
# (highest privileges, on demand only - never on a schedule).
#
# Flow: the WinUI app writes a command to gpu_clock_command.txt, then triggers
# the task via: schtasks /run /tn "AIWorkflowCenter GPU Clock Lock"
# This script runs the matching nvidia-smi lock/revert and writes the outcome
# to gpu_clock_result.txt as "ok|<message>" or "fail|<message>".
# Maximum clocks are queried from the GPU itself, so the values fit any Nvidia card.

$ErrorActionPreference = 'Continue'

$DataDir    = Join-Path $env:LOCALAPPDATA 'AIWorkflowCenter'
$CmdFile    = Join-Path $DataDir 'gpu_clock_command.txt'
$ResultFile = Join-Path $DataDir 'gpu_clock_result.txt'
$LogFile    = Join-Path $DataDir 'gpu_clock_log.txt'

function Write-Log([string]$Message) {
    try {
        Add-Content -Path $LogFile -Value ('[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message)
    } catch { }
}

function Write-Result([bool]$Ok, [string]$Message) {
    $status = if ($Ok) { 'ok' } else { 'fail' }
    try { Set-Content -Path $ResultFile -Value ($status + '|' + $Message) } catch { }
}

function Invoke-NvidiaSmi([string[]]$Arguments) {
    $output = (& nvidia-smi @Arguments 2>&1 | Out-String).Trim()
    $code = $LASTEXITCODE
    Write-Log ('nvidia-smi {0} -> exit {1}: {2}' -f ($Arguments -join ' '), $code, $output)
    return @{ Code = $code; Output = $output }
}

# Filled in from the GPU itself below.
$script:MaxGr = ''
$script:MaxMem = ''

function Lock-Graphics {
    if (-not $script:MaxGr) { return @{ Ok = $false; Message = 'could not query max graphics clock' } }
    $r = Invoke-NvidiaSmi @('-lgc', ($script:MaxGr + ',' + $script:MaxGr))
    if ($r.Code -eq 0) {
        return @{ Ok = $true; Message = ('graphics clock locked at {0} MHz' -f $script:MaxGr) }
    }
    return @{ Ok = $false; Message = ('graphics lock failed: ' + $r.Output) }
}

function Lock-Memory {
    if (-not $script:MaxMem) { return @{ Ok = $false; Message = 'could not query max memory clock' } }
    $r = Invoke-NvidiaSmi @('-lmc', ($script:MaxMem + ',' + $script:MaxMem))
    if ($r.Code -eq 0) {
        return @{ Ok = $true; Message = ('memory clock locked at {0} MHz' -f $script:MaxMem) }
    }
    return @{ Ok = $false; Message = ('memory lock failed: ' + $r.Output) }
}

function Revert-Graphics {
    $r = Invoke-NvidiaSmi @('-rgc')
    if ($r.Code -eq 0) { return @{ Ok = $true; Message = 'graphics clock lock released' } }
    return @{ Ok = $false; Message = ('graphics revert failed: ' + $r.Output) }
}

function Revert-Memory {
    $r = Invoke-NvidiaSmi @('-rmc')
    if ($r.Code -eq 0) { return @{ Ok = $true; Message = 'memory clock lock released' } }
    return @{ Ok = $false; Message = ('memory revert failed: ' + $r.Output) }
}

try {
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
    Remove-Item $ResultFile -Force -ErrorAction SilentlyContinue

    if (-not (Test-Path $CmdFile)) {
        Write-Result $false 'no command file found'
        Write-Log 'no command file found'
        exit 1
    }

    $command = (Get-Content $CmdFile -Raw).Trim()
    Remove-Item $CmdFile -Force
    Write-Log ('command received: {0}' -f $command)

    $line = (& nvidia-smi --query-gpu=clocks.max.gr,clocks.max.mem --format=csv,noheader,nounits | Select-Object -First 1)
    if ($line) {
        $parts = $line -split ','
        if ($parts.Count -ge 2) {
            $script:MaxGr  = $parts[0].Trim()
            $script:MaxMem = $parts[1].Trim()
        }
    }
    Write-Log ('max clocks: graphics={0} memory={1}' -f $script:MaxGr, $script:MaxMem)

    $steps = switch ($command) {
        'lock-graphics'   { @('Lock-Graphics') }
        'lock-memory'     { @('Lock-Memory') }
        'lock-all'        { @('Lock-Graphics'; 'Lock-Memory') }
        'revert-graphics' { @('Revert-Graphics') }
        'revert-memory'   { @('Revert-Memory') }
        'revert-all'      { @('Revert-Graphics'; 'Revert-Memory') }
        default           { $null }
    }

    if (-not $steps) {
        Write-Result $false ('unknown command: ' + $command)
        Write-Log ('unknown command: ' + $command)
        exit 1
    }

    $ok = $true
    $messages = @()
    foreach ($step in $steps) {
        $r = & $step
        if (-not $r.Ok) { $ok = $false }
        $messages += $r.Message
    }

    $message = $messages -join '; '
    Write-Result $ok $message
    Write-Log ('result: {0} | {1}' -f $(if ($ok) { 'ok' } else { 'fail' }), $message)
    if ($ok) { exit 0 } else { exit 1 }
}
catch {
    Write-Result $false $_.Exception.Message
    Write-Log ('fatal: ' + $_.Exception.Message)
    exit 1
}
