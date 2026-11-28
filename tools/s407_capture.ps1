# S4-07: one PresentMon capture of Azahar (azahar.exe) or 4u-native (MH4U.exe) on the director's PC,
# for docs/testing/s4-07-comparacion-renderers.md. The CSV goes to artifacts/S4-07-pc/capturas/<name>.csv
# (private: artifacts/ is not versioned), and tools/s407_gpu.py reads it.
#
#   powershell -ExecutionPolicy Bypass -File tools\s407_capture.ps1 azahar-aldea-2x
#
# PresentMon needs administrator rights to read the GPU's events, so the script asks for them first.
# Then it waits $Delay seconds (time to click back into the game and stand still), records $Seconds
# seconds, beeps, and prints how many frames it saw and how busy the GPU was, as a first check.
#
# When nvidia-smi is on the PATH, the GPU's clocks, temperature and power are logged every 500 ms for
# the whole capture to <name>-reloj.csv. Test B (docs/testing/s6-prueba-b-reloj-fijo.md) locks the
# clock with nvidia-smi -lgc, and that log is what shows the lock held.
param(
    [Parameter(Mandatory = $true)][string]$Name,
    [int]$Seconds = 60,
    [int]$Delay = 15
)
$ErrorActionPreference = 'Stop'

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Start-Process powershell -Verb RunAs -Wait -ArgumentList @(
        '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", $Name, $Seconds, $Delay)
    exit
}

$pc = Join-Path (Split-Path -Parent $PSScriptRoot) 'artifacts\S4-07-pc'
$presentMon = Join-Path $pc 'presentmon-2.6.0\PresentMon-2.6.0-x64.exe'
$outDir = Join-Path $pc 'capturas'
$out = Join-Path $outDir "$Name.csv"
New-Item -ItemType Directory -Force $outDir | Out-Null
if (Test-Path $out) {
    Write-Host "Ya existe $Name.csv. Usá otro nombre (por ejemplo $Name-b)."
    Read-Host 'Enter para cerrar'
    exit 1
}

$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
$clockLog = $null
if ($smi) {
    $clockOut = Join-Path $outDir "$Name-reloj.csv"
    $clockLog = Start-Process -FilePath $smi.Source -PassThru -WindowStyle Hidden -ArgumentList @(
        '--query-gpu=timestamp,clocks.gr,clocks.mem,temperature.gpu,power.draw',
        '--format=csv,noheader,nounits', '-lms', '500', '-f', "`"$clockOut`"")
}

Write-Host "Captura '$Name': volvé al juego y quedate quieto. Empieza en $Delay s y dura $Seconds s."
& $presentMon --process_name azahar.exe --process_name MH4U.exe --output_file $out `
    --delay $Delay --timed $Seconds --terminate_after_timed --no_console_stats | Out-Null
if ($clockLog) { Stop-Process -Id $clockLog.Id -ErrorAction SilentlyContinue }
[console]::Beep(880, 300); [console]::Beep(1175, 300)

$rows = @()
if (Test-Path $out) { $rows = @(Import-Csv $out) }
if ($rows.Count -eq 0) {
    Write-Host "No se registró ningún cuadro de azahar.exe ni de MH4U.exe. Avisale al agente."
} else {
    foreach ($app in ($rows | Group-Object Application)) {
        # The span is the sum of the gaps between presents (milliseconds), so it does not depend on
        # CPUStartTime's unit; the first row's gap reaches back before the capture, so it is left out.
        $valid = @($app.Group | Select-Object -Skip 1 | Where-Object { $_.MsBetweenPresents -ne 'NA' })
        $spanMs = ($valid | ForEach-Object { [double]$_.MsBetweenPresents } | Measure-Object -Sum).Sum
        $busyMs = ($valid | Where-Object { $_.MsGPUBusy -ne 'NA' } | ForEach-Object { [double]$_.MsGPUBusy } |
            Measure-Object -Sum).Sum
        if ($spanMs -gt 0) {
            Write-Host ("{0}: {1} cuadros presentados en {2:N1} s ({3:N1} por segundo), GPU ocupada {4:N1} %" -f
                $app.Name, $valid.Count, ($spanMs / 1000), ($valid.Count * 1000 / $spanMs), (100 * $busyMs / $spanMs))
        }
    }
}
if ($clockLog -and (Test-Path $clockOut)) {
    $mhz = @(Get-Content $clockOut | ForEach-Object { $f = $_ -split ','; if ($f.Count -ge 2) { $f[1].Trim() } } |
        Where-Object { $_ -match '^\d+' } | ForEach-Object { [double]$_ })
    if ($mhz.Count -gt 0) {
        $stat = $mhz | Measure-Object -Minimum -Maximum
        Write-Host ("Reloj de la GPU: {0}-{1} MHz en {2} lecturas" -f $stat.Minimum, $stat.Maximum, $mhz.Count)
    }
}
Read-Host 'Listo. Enter para cerrar'
