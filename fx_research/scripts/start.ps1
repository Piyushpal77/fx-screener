$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
$python = Join-Path $root '.venv\Scripts\python.exe'
if (!(Test-Path $python) -or !(Test-Path 'web\dist\index.html')) { throw 'Install dependencies and build the terminal first.' }
New-Item -ItemType Directory -Force -Path runtime | Out-Null
function Start-FxResearchProcess([string]$name,[string[]]$arguments) {
    $pidFile = "runtime\$name.pid"
    if(Test-Path $pidFile) {
        $previous = Get-Process -Id ([int](Get-Content $pidFile)) -ErrorAction SilentlyContinue
        if ($previous -and $previous.ProcessName -like 'python*') { return }
        Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
    }
    $job = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardError "runtime\$name.err.log" -RedirectStandardOutput "runtime\$name.log"
    $job.Id | Set-Content $pidFile
}
Start-FxResearchProcess 'worker' @('-u','-m','src.worker')
Start-FxResearchProcess 'terminal' @('-m','uvicorn','src.api:app','--host','127.0.0.1','--port','8765','--no-access-log')
Write-Output 'FX Research http://127.0.0.1:8765/'
