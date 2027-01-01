param($KSP='A:/SteamLibrary/steamapps/common/Kerbal Space Program')
$ErrorActionPreference='Stop'
$plugins="$PSScriptRoot/GameData/RoosterWorksStationSupport/Plugins"
New-Item -ItemType Directory -Force $plugins | Out-Null
$m="$KSP/KSP_x64_Data/Managed"
& "$env:windir/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /target:library "/out:$plugins/RWPortRCS.dll" "/reference:$m/Assembly-CSharp.dll" "/reference:$m/UnityEngine.dll" "/reference:$m/UnityEngine.CoreModule.dll" "/reference:$m/UnityEngine.UI.dll" "$PSScriptRoot\ModuleRWPortRCS.cs"
if ($LASTEXITCODE) {throw 'Compile failed'}

