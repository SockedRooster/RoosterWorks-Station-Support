param([string]$KspRoot="A:/SteamLibrary/steamapps/common/Kerbal Space Program",[switch]$LightsOnly)
$managed=Join-Path $KspRoot 'KSP_x64_Data/Managed'
$plugins=Join-Path $PSScriptRoot 'GameData/RoosterWorksStationSupport/Plugins'
New-Item -ItemType Directory -Force $plugins | Out-Null
$refs=@('Assembly-CSharp','UnityEngine','UnityEngine.CoreModule','UnityEngine.AnimationModule','UnityEngine.PhysicsModule','UnityEngine.UI') | ForEach-Object { "/reference:$(Join-Path $managed ($_+'.dll'))" }
& "$env:windir/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /target:library /optimize+ "/out:$plugins\StationSupportLights.dll" @refs "$PSScriptRoot\ModuleRWApproachBlink.cs" "$PSScriptRoot\ModuleRWServicePassage.cs" "$PSScriptRoot\RWStationEditor.cs" "$PSScriptRoot\RWDetailLOD.cs"
if($LASTEXITCODE){throw "C# build failed"}
if ($LightsOnly) {return}

& "$env:windir/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /target:library /optimize+ "/out:$plugins\StationSupportRadiatorCompatibility.dll" @refs "$PSScriptRoot\RadiatorCompatibility.cs"
if($LASTEXITCODE){throw "Radiator compatibility build failed"}

