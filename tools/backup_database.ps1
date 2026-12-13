# Run as the Windows account that owns the backup. Only encrypted archives reach disk.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$vault = Join-Path $env:LOCALAPPDATA 'StudioManagementPlatform/backups/daily'
[void][IO.Directory]::CreateDirectory($vault)
$acl = New-Object System.Security.AccessControl.DirectorySecurity
$acl.SetAccessRuleProtection($true,$false)
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow'))
$existing = Get-Acl -LiteralPath $vault
$section = [Security.AccessControl.AccessControlSections]::Access
if ($existing.GetSecurityDescriptorSddlForm($section) -ne $acl.GetSecurityDescriptorSddlForm($section)) {
    $directory = Get-Item -LiteralPath $vault
    if ($PSVersionTable.PSVersion.Major -ge 7) {
        [IO.FileSystemAclExtensions]::SetAccessControl($directory,$acl)
    } else {
        $directory.SetAccessControl($acl)
    }
}
$log = Join-Path $vault 'backup.log'
try {
    & (Join-Path $root '.venv/Scripts/python.exe') (Join-Path $PSScriptRoot 'database_archive.py') backup
    if ($LASTEXITCODE -ne 0) { throw 'Yedekleme tamamlanamadı.' }
    Add-Content -LiteralPath $log -Value ((Get-Date -Format o) + ' OK')
} catch {
    Add-Content -LiteralPath $log -Value ((Get-Date -Format o) + ' FAILED')
    throw 'Yedekleme başarısız. Hedefi ve PostgreSQL bağlantısını kontrol edin.'
}
