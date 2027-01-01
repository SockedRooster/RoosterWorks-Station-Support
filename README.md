# RoosterWorks Station Support

Build a station around an open truss, add storage or power inside it, then fly each section into place using its docking port. Station Support includes 60 visible parts for Kerbal Space Program 1.12.5.

## Install

1. Close KSP. Install ModuleManager and B9 Part Switch. Check that both are compatible with KSP 1.12.5.
2. If upgrading, remove the previous RoosterWorksStationSupport folder from GameData. Merging folders can leave obsolete reactor patches behind.
3. Extract the player ZIP into the KSP directory. The resulting path should be `GameData/RoosterWorksStationSupport/Parts`. Avoid a second GameData folder inside the first.
4. Start KSP. Search for **RoosterWorks** under Structural and Coupling. For automatic square alignment and top-to-bottom pairing, install Harmony as well.

Back up important saves before upgrading. Existing craft were outside the scope of this release's testing.

## Choose a frame

All three families come in 1.25 m, 2.5 m, 3.75 m and 5 m sizes.

| Family | Lengths | Connections |
| --- | --- | --- |
| Hexagonal | Medium and Long | Six tapered adapters connect the four diameters |
| Octagonal | Medium and XL | Round hubs, reducers and round docking ports |
| Square | Medium and XL, plus Short and Long at 5 m | Four side pads, square hubs, square docking ports, square-to-round adapters and square reducers (3.75 to 2.5 m and 2.5 to 1.25 m) |

The catalog includes 26 straight girders, 8 six-way hubs, 18 adapters and reducers, and 8 docking ports. Switch between open framing and white or grey armor independently of the interior. For a straight girder or storage hub, choose a service core, battery, mixed battery and monopropellant pack, propellant tanks or xenon storage. Medium LF/Ox girders show separate tanks.

## Assemble a junction

Use **4× radial symmetry** on a hub side node with all four sides clear. With Harmony installed, choose **2× radial symmetry** and attach to the top or bottom when both ends are free. Square girders align their faces to round junctions automatically. Square hubs have flat-edged openings on all six faces. Pick up a section to move it or Alt-click on Windows to copy it while keeping its current roll.

## Fly and dock

1. Fit a port with its docking face exposed. It provides crewless control, target-capable SAS, a small reaction wheel, battery, short-range antenna and monopropellant. Plan a relay link or fit a stronger antenna for distant operations. Stock CommNet settings apply.
2. Enable vessel RCS and check the port's local RCS setting. While translating, port jets prioritize translation and leave attitude control to reaction wheels and other RCS blocks. Release translation to resume port rotation. Use the approach light or toggle **Approach blink**. Flash period sets the full on/off cycle.
3. Approach a matching port manually. Square pairs help align to the nearest quarter turn during final capture. The ports do not fly the approach.
4. An occupied face locks its local jets and switches off its light. Other RCS blocks remain available. Occupied probes enter standby unless one is needed for backup control. A service sleeve appears when docked.
5. After separation the sleeve retracts, local RCS returns to its previous setting and the light remains off until you turn it on.

Small fittings disappear as you zoom out in external flight view and return when you zoom back in. This only affects rendering.

## Optional integrations

| Install | What it enables |
| --- | --- |
| Harmony | Automatic square orientation, paired top/bottom hub placement and editor resource simulation fixes |
| VAB Organizer | Separate truss families, Truss Hubs, Truss Adapters and Docking Ports |
| SystemHeat and Community Resource Pack | Fission Power on 25 eligible girders. The six 1.25 m reactors have integrated cooling. Fit external radiators on larger units and check that they share the reactor's heat loop. |
| Kerbalism with the Default profile and Community Resource Pack | Life support on 26 girders and one combined carbon dioxide, ammonia, hydrogen and nitrogen option on 34 girders and hubs |
| KRnD | Storage parts are excluded from upgrades to protect switchable resource capacity |

Near Future Electrical is optional. Reactor models and materials are included. Station Modules, Ground Modules and Inflatable Fuel Depot are companion packs and install separately.

## Support and licensing

Report issues in the [issue tracker](https://github.com/SockedRooster/RoosterWorks-Station-Support/issues). Include the part size, selected variants, steps to reproduce, mod versions and KSP.log.

© 2026 SockedRooster. All .mu, .png and .dds assets are All Rights Reserved. Redistribution or reuse requires express permission. All other files are MIT licensed. See [LICENSE](LICENSE).
