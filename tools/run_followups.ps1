[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateSet('studio_management', 'studio_demo_4c', 'test_studio_management')]
    [string]$Database
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $env:LOCALAPPDATA 'StudioManagementPlatform\logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$log = Join-Path $logDir ('followups-' + (Get-Date -Format 'yyyy-MM') + '.log')
$env:POSTGRES_DB = $Database
if ($Database -ne 'studio_management') { $env:NOTICE_EMAIL_ENABLED = 'False' }
function Write-RunStatus([string]$Status) {
    Add-Content -LiteralPath $log -Encoding utf8 -Value ("{0:o} {1} {2}" -f [DateTimeOffset]::Now, $Database, $Status)
}
Write-RunStatus 'START'
try {
    & (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $root 'manage.py') notify_followups --expected-database $Database *> $null
    if ($LASTEXITCODE -ne 0) { throw 'Komut tamamlanamadi.' }
    Write-RunStatus 'OK'
} catch {
    Write-RunStatus 'FAILED'
    exit 1
}
exit 0
