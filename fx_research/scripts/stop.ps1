$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
$python = Join-Path $root '.venv\Scripts\python.exe'
foreach ($name in @('terminal','worker')) {
    $file = "runtime\$name.pid"
    if (!(Test-Path $file)) { continue }
    $processId = [int](Get-Content $file)
    $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$processId"
    if (!$parent) {
        Remove-Item $file -Force -ErrorAction SilentlyContinue
        continue
    }
    $signature = if ($name -eq 'terminal') {'-m uvicorn src.api:app --host 127.0.0.1 --port 8765'} else {'-m src.worker'}
    if ($parent.ExecutablePath -ne $python -or !$parent.CommandLine.Contains($signature)) {
        Remove-Item $file -Force -ErrorAction SilentlyContinue
        throw "Unrelated process using saved $name PID"
    }
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId=$processId"
    foreach ($child in $children) {
        if ($child.Name -eq 'python.exe' -and $child.CommandLine.Contains($signature)) {
            Stop-Process -Id $child.ProcessId -ErrorAction SilentlyContinue
        }
    }
    if (!$children) { Stop-Process -Id $processId -ErrorAction SilentlyContinue }
    Remove-Item $file -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 2
