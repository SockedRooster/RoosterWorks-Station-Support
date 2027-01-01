# Building v1.1.2

The root GameData folder is the verified runtime tree. Players should use the release ZIP. The Source directory contains the original generators, plugin code and offline checks. Geometry/Input holds the earlier meshes and part definitions used to derive the new models. Shared finishes are read from the root GameData folder.

Use a clean checkout on Windows with Python 3.11 or later, NumPy, Pillow, Bahnschrift, .NET Framework 4 and KSP 1.12.5. From Source in PowerShell, set $ksp to the KSP installation directory and run these commands in order.

```powershell
.\build-light.ps1 -KspRoot $ksp
.\PortRCS\compile.ps1 -KSP $ksp
python PortRCS/build.py
python build.py
python verify.py
```

The new ZIP is written under Source. Use a fresh working directory for each build. Compiler timestamps and compression may differ. The build does not deploy to KSP. The separate editor test also needs Harmony and the .NET SDK.

## Packaging the committed runtime

Run `python Tools/package_release.py` from the repository root to package the verified runtime directly. Historical development scripts and previews can be recovered from Git history; older visual-review checks may require those previews.
