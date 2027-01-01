# Station Support development guidance

- Read BUILD.md for the current build and verification commands.
- GameData is the accepted player runtime; do not change it during source-only cleanup.
- Source/build.py, Source/verify.py and Source/PortRCS are the current build workflow. Source/Geometry contains required build inputs and utilities.
- Tools/package_release.py packages the accepted runtime and generates checksums. Do not bypass the runtime hash assertion.
- Original Blender/FBX assets and historical conversion utilities are retained for authoring and provenance. Do not rerun old conversion scripts against current runtime without explicit intent.
- Historical revamp scripts and baselines are available in Git history; do not restore them merely to perform the current build.
- Do not claim build or in-game validation unless actually executed.
