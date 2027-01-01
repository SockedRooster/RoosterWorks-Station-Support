# Station Support changelog

## 1.1.2

- Added the 1.25 m square hub and square-to-round adapter, plus 3.75 to 2.5 m and 2.5 to 1.25 m square reducers.
- Combined static meshes and simplified small fittings at a distance in flight. Close views retain full geometry.
- Reduced repeated command source checks, light checks and passage updates on docked ports.

### Docking control

- Reduced port jet thrust by 25% and gave translation priority over rotation on all eight ports.

### Editor compatibility

- With Harmony installed, the editor registers new tank contents in the simulation before updating resource flow.

## Cumulative changes since 1.0.10

### Construction

- Expanded hexagonal, octagonal and square trusses across four diameters through 5 m. Added square hubs, docking ports, side mounting pads, square-to-round transitions and two square-to-square reducers.
- Added separate VAB Organizer categories for frame families, hubs, adapters and ports.
- Enabled four-way side symmetry. With Harmony, added two-way axial placement and square alignment. Rebuilt square hub openings and cable routes to match the girder flats on all six faces. Updated pickup and duplication to preserve the visible roll.
- Reworked shared finishes, cable routing, junction boxes, hub connectors, service passages and tank fittings. Split the LF/Ox visuals on Medium girders into two vessels.

### Docking

- Added crewless probe control, SAS, integrated RCS and monopropellant to eight ports. Occupied ports lock local jets and keep one backup command source when needed.
- Added quarter-turn assistance and damping during square capture, automatic service sleeves and face-dependent light controls. Reworked blinking to support repeated cycles.

### Storage, power and performance

- Rebalanced frame mass, propellant volume, dry tank mass and career pricing. Armor and service passages contribute to cost.
- Added combined Kerbalism process gases and expanded life support options. Added SystemHeat fission options with passive cooling at 1.25 m and external cooling at larger sizes.
- Shared round hub collision shapes between armor colors, simplified rectangular collision surfaces and reduced repeated vessel scans by occupied ports.
- Removed the obsolete reactor override. Replace the previous mod folder when upgrading.

See the README for dependencies, installation and operational limits.

## Historical fixes

- v1.0.8-dev.2: Removed unused trailing texture entries from six models to correct loader errors; rounded two entryCost values to integers. Original part IDs and geometry were preserved.
- v1.0.10: Added wired adapters, storage hubs, docking couplers, Kerbalism interiors and battery capacity protection. The historical blink issue was subsequently addressed.
