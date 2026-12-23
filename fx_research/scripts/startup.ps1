param(
    [switch]$Remove
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$startScript = Join-Path $PSScriptRoot 'start.ps1'
$startupDir = [Environment]::GetFolderPath('Startup')
if (!$startupDir -and $env:APPDATA) {
    $startupDir = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup'
}
if (!$startupDir -or !(Test-Path -LiteralPath $startupDir)) {
    throw 'Could not locate the Windows Startup folder.'
}
$shortcutPath = Join-Path $startupDir 'FX Research.lnk'

if ($Remove) {
    if (Test-Path -LiteralPath $shortcutPath) {
        Remove-Item -LiteralPath $shortcutPath -Force
        Write-Output "Removed FX Research auto-start shortcut: $shortcutPath"
    } else {
        Write-Output 'No FX Research auto-start shortcut found.'
    }
    exit 0
}

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = 'powershell.exe'
$shortcut.Arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$startScript`""
$shortcut.WorkingDirectory = $root
$shortcut.Description = 'Start FX Research background worker and local terminal'
$shortcut.Save()
Write-Output "Installed FX Research auto-start shortcut: $shortcutPath"
