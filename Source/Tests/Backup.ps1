$ErrorActionPreference='Stop'
$source=Get-Content "$PSScriptRoot/../ModuleRWServicePassage.cs" -Raw
($source -split '// Saved vessels')[0].Substring($source.IndexOf('public class ModuleRWPortCommand')) | Set-Content "$env:TEMP/RWBackupSource.cs"
& "$env:windir/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo "/out:$env:TEMP\RWBackupTest.exe" "$env:TEMP\RWBackupSource.cs" "$PSScriptRoot\Backup.cs"
if($LASTEXITCODE){throw 'compile failed'}
& "$env:TEMP\RWBackupTest.exe"
if($LASTEXITCODE){throw 'test failed'}


