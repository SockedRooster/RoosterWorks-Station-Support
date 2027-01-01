param([string]$KspRoot="A:/SteamLibrary/steamapps/common/Kerbal Space Program")
$ErrorActionPreference="Stop"
$out=Join-Path $env:TEMP "RWEditorTest"
New-Item -ItemType Directory -Force $out | Out-Null
Copy-Item -LiteralPath "$KspRoot/GameData/000_Harmony/0Harmony.dll" -Destination $out -Force
$vec=(Get-Item 'C:/Program Files/dotnet/sdk/*/Containers/tasks/net472/System.Numerics.Vectors.dll' | Select-Object -Last 1).FullName
Copy-Item -LiteralPath $vec -Destination $out -Force
& "$env:windir/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /r:System.Numerics.dll "/r:$out\0Harmony.dll" "/r:$vec" "/out:$out\Test.exe" "$PSScriptRoot\Editor.cs" "$PSScriptRoot\..\RWStationEditor.cs"
if($LASTEXITCODE){throw "compile failed"}
Push-Location "$PSScriptRoot/.."
try { & "$out\Test.exe" } finally { Pop-Location }
if($LASTEXITCODE){throw "editor tests failed"}
