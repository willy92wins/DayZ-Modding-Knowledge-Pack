# P3D and model.cfg Anatomy of the Vanilla 1.30 Motorbikes (`Motorbike_01`, `Motorbike_02`)

What the engine, the config and the script find in the two vanilla models, and so what the model of a new bike has to offer them. The models are Bohemia's data: this file gives names, who reads them and a few measures, not their full contents.

> **Status: `parsed`.** Read on 2026-12-27 from the ODOL v56 files of `vehicles_singletrack.pbo` 1.30.164484 with an unpublished reader. Not checked in game, nor against Bohemia's `model.cfg`, which is not distributed.
> **Axes**: metres; X lateral, Y up, Z along the bike with the FRONT at −Z, so the headlight has negative Z and the exhaust positive Z.
> **The rest of the data, in your own copy of the game**: `model_info` (size, memory points, animations, proxies) and `pbo_inspect` of dayzmake, which reads ODOL v53 to v56 ([`_shared/dayzmake-mcp.md`](../../_shared/dayzmake-mcp.md)). They were not run for this file.

---

## 1. Measures

| | `Motorbike_01` | `Motorbike_02` |
|---|---|---|
| Mass | 85 kg | 118 kg |
| Centre of mass (y, z) | 0.276, −0.046 | 0.448, −0.038 |
| Wheel centres | z −0.673 and +0.544, y 0.270 | z −0.713 and +0.690, y 0.301 |
| Wheelbase | 1.216 m | 1.402 m |
| Diameter of the wheel model, and twice the config `radius` | 0.579 m, 0.58 m | 0.600 m, 0.63 m |
| Visual LODs | 5, from 33,692 to 832 faces | 7, from 17,091 to 226 faces |
| Geometry | 11 components, 96 faces | 9 components, 114 faces |
| View Geometry, Fire Geometry | 671 and 639 faces | 1,033 and 992 faces |
| Named properties | Geometry: `autocenter=0`, `class=vehicle`, `lodnoshadow=1`. View and Fire: `autocenter=0`, `lodnoshadow=1` | Geometry: `autocenter=0`. View and Fire: none |
| Skeleton, animations | 35 bones, 44 animations | 37 bones, 60 animations |

Neither has a shadow LOD, a ViewPilot or a LandContact.

## 2. Bones, animations and proxies

- **Front**: `drivewheel` → `damper_1` → `wheel_1`, so the handlebars carry the fork and the wheel.
- **Rear**: `damper_2` → `wheel_2`.
- **Bones with no parent**, in both: `crewdriver`, `crewcodriver`, `seat_driver`, `kickstand`, `reflector_1_1`, `engine`, `battery`, `seat` and `damper_2_debug`. The needles hang from `drivewheel`, except `dial_fuel` of `Motorbike_02`.

| Source | Moves | `Motorbike_01` | `Motorbike_02` | Driven by |
|---|---|---|---|---|
| `turnfront` | `drivewheel` | ±90° for a source of ±π/2 | the same | engine, `animTurn` of `Front` |
| `wheelfront`, `wheelback` | `wheel_1`, `wheel_2` | 360° for 0 to 2π | the same | engine, `animRotation` |
| `damperfront` | `damper_1` | slides −0.066 to +0.066 m | slides −0.010 to +0.250 m | engine, `animDamper` of `Front` |
| `damperback` | `damper_2`, the swingarm | turns −6.9° to +9.2° | turns −20° to +30° | engine, `animDamper` of `Rear` |
| `damperback` | `damper_2_debug` | slides −0.043 to +0.058 m | slides −0.187 to +0.313 m | the same |
| `kickstand` | `kickstand` | turns 76° | turns 4° | engine; the constructor calls `SetKickstand(1)` (`MotorbikeScript.c:144`) |
| `speed` | `dial_speed` | 290° for 0 to 80 | 250° for 0 to 120 | engine |
| `enginerpm`, `fuel` | `dial_rpm`, `dial_fuel` | – | 280° and 250° for 0 to 1 | engine |
| `coolant` | `dial_temp` | – | 135° for 0 to 1 | a `user` source that no script moves |
| `seatdriver` | `seat_driver` | 110° for 0 to 1 | – | script, `SeatDriver` ([config-contract.md](config-contract.md) §3) |

- **The slides are the travel of the config**: `damper_1` and `damper_2_debug` go from −`travelMaxDown` to +`travelMaxUp` of their wheel ([config-contract.md](config-contract.md) §2). The visible rear part is a swingarm, so its travel is an angle.
- **Small parts**: on `Motorbike_01`, `turnfront` and `damperfront` also move `damper_1_1` to `damper_1_17`. On `Motorbike_02`, `turnfront` also moves `drivewheel_0` to `drivewheel_9`, and `damperback` has 39 more animations for the rocker, the shock, the chain and the mudguard, two of them corrections of the kickstand.
- **Sources that the config declares and no animation uses**: `damper_1`, `damper_2`, `HideDestroyed_*`, `AnimHitWheel_*` and `turnback`. The bones `damper_1` and `damper_2` are another thing: `damperfront` and `damperback` move them.

| Proxy in the first LOD | Bone on `Motorbike_01` | Bone on `Motorbike_02` |
|---|---|---|
| `crew_driver`, twice, one on top of the other | `crewdriver`, `crewcodriver`, at (0, 0, 0.04) | the same, at (0, 0, 0.07) |
| the two wheels | `wheel_1`, `wheel_2` | the same |
| `replacement_headlight` | `drivewheel` | `reflector_1_1` |
| `sparkplug` | none | none, twice |
| exhaust | none | – |
| windscreen | – | `drivewheel` |
| left and right shields | – | none |

## 3. Names that the config and the script look for

The models hold these names in lower case; the config and the script write some with capitals (`crewDriver`, `dmgZone_front`, `ptcExhaust_end`). "All" is every visual LOD, View Geometry and Fire Geometry.

| Name | Where both models have it | Who looks for it |
|---|---|---|
| `seat_driver` | Memory, View and Fire Geometry | `Crew.actionSel` ([config-contract.md](config-contract.md) §1) |
| `crewdriver`, `crewcodriver` | all | `Crew.proxyPos` |
| `pos_driver`, `pos_codriver` and their `_dir` | Memory; x −0.60 and +0.60 on `Motorbike_01`, −0.57 and +0.57 on `Motorbike_02` | `Crew.getInPos`, `Crew.getInDir` |
| `wheel_1`, `wheel_2` | all | the bones of the wheel proxies |
| `wheel_1_damper_land`, `wheel_2_damper_land` | Geometry, one box each | `wheelHub` |
| `geotohide` | Geometry (§4) | `speedGeoms[]` |
| `dmgzone_*`, one per zone | LOD 1, Memory, View and Fire Geometry | `componentNames[]` and `memoryPoints[]` of `DamageSystem` |
| `camo*`, `lights_front`, `lights_brake`, `lights_rear` | visual LODs, as sections | `hiddenSelections[]` |
| `drivewheel` | visual LODs | `MotorbikeScript.c:1125`, to hang the headlight beam from it |
| `light_1_1`, `light_1_2_reverse` | Memory | `MotorbikeScript.c:69, 71`: headlight and rear light |
| `light_1_1_dir` | Memory | declared in `MotorbikeScript.c:70`; the only line that uses it is commented out (`:1126`) |
| `engine` | Memory | `MotorbikeScript.c:139-140`, the point for the water depth |
| `ptcexhaust_start`, `ptcexhaust_end`, `ptcdustpos` | Memory | `MotorbikeScript.c:184, 188, 200` |
| `ptcEnginePos` | **in neither** | `MotorbikeScript.c:201`. Without it the smoke of the engine gets the zero vector (`VehicleVFXComponent.c:115-121`), so add it to a new bike |
| `refill` | Memory and View Geometry | `Transport.c:121-124`, and `ActionFillFuel.c:54-62`, which wants it on the component that the player looks at |
| `reflector_1_1`, `sparkplug` | View Geometry | the slots of the headlight and the spark plug |

## 4. Geometry: what `geotohide` holds

`geotohide` is not the kickstand. It holds the lower boxes of the body: 5 of the 11 components of `Motorbike_01` (y 0.187 to 0.614 m) and 3 of the 9 of `Motorbike_02` (y 0.283 to 0.749 m). What stays when it is hidden is the upper boxes and the two `wheel_*_damper_land`. Neither Geometry LOD has a box for the kickstand, which is only a selection of the visual LODs. What the engine compares with `speedGeomActivation` cannot be read in the files.

## 5. Wheel models

Each wheel is a model of its own, whole and ruined, with its own Geometry (`autocenter=0`), View and Fire Geometry, and a Memory LOD of 5 points. The mass is 4.86 kg, and 4.0 kg for the ruined ones of `Motorbike_02`. The diameter of the ruined Geometry is that of the whole wheel on `Motorbike_01`; on `Motorbike_02` it goes down from 0.602 to 0.551 m in front and to 0.513 m behind.

## 6. Differences with 1.30.164014

Skeletons, animations and LOD 1 selections are the same on both builds. In Memory, `Motorbike_01` gained `engine`, `axis_kickstart` and `starter_lever` and moved `dmgzone_engine`; `Motorbike_02` moved those first three and gained one point per shield.
