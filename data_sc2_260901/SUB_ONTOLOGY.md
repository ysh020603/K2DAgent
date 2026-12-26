# SC2 Building and Unit SubOntology — 2026-09-01

The 109 classification records are retained from the 2026-07-01 release,
but their members are now typed against the separate Building and Unit collections.

## Summary

| Class scope | Count |
|---|---|
| Total | 109 |
| Unit-only | 57 |
| Building-only | 15 |
| Mixed | 37 |

Each record retains `members` for compatibility and adds `unit_members`,
`building_members`, `entity_types`, and `member_counts`. A former root
parent of `Unit` is rewritten to `Unit`, `Building`, or both according to
the actual members. Secondary class-to-class parents remain unchanged.

## Classes

### AirAttackers

- Level: `dimension_a`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (29): `InfestorTerran`, `Mothership`, `ChangelingMarineShield`, `ChangelingMarine`, `VikingFighter`, `Marine`, `Ghost`, `Thor`, `Battlecruiser`, `Stalker`, `Phoenix`, `VoidRay`, `Interceptor`, `Hydralisk`, `Mutalisk`, `Corruptor`, `Queen`, `Archon`, `GhostNova`, `Tempest`, `WidowMineBurrowed`, `Liberator`, `ThorAP`, `Cyclone`, `DevourerMP`, `CorsairMP`, `ScoutMP`, `ArbiterMP`, `ScourgeMP`
- Building members (5): `MissileTurret`, `AutoTurret`, `PhotonCannon`, `SporeCrawler`, `NydusCanalAttacker`
- Ontology-scope relations: 0

### AirUnits

- Level: `dimension_a`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (43): `Mothership`, `VikingFighter`, `Medivac`, `Banshee`, `Raven`, `Battlecruiser`, `Nuke`, `Phoenix`, `Carrier`, `VoidRay`, `WarpPrism`, `Observer`, `Interceptor`, `Overlord`, `Mutalisk`, `Corruptor`, `BroodLordCocoon`, `BroodLord`, `OverlordCocoon`, `Overseer`, `WarpPrismPhasing`, `MothershipCore`, `Oracle`, `Tempest`, `Viper`, `TowerMine`, `Liberator`, `LocustMPFlying`, `GuardianCocoonMP`, `GuardianMP`, `DevourerCocoonMP`, `DevourerMP`, `LiberatorAG`, `ReleaseInterceptorsBeacon`, `CorsairMP`, `ScoutMP`, `ArbiterMP`, `ScourgeMP`, `QueenMP`, `TransportOverlordCocoon`, `OverlordTransport`, `ObserverSiegeMode`, `OverseerSiegeMode`
- Building members (8): `PointDefenseDrone`, `CommandCenterFlying`, `FactoryFlying`, `StarportFlying`, `BarracksFlying`, `OrbitalCommandFlying`, `BypassArmorDrone`, `RavenRepairDrone`
- Ontology-scope relations: 2

### Armored

- Level: `dimension_a`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (50): `Colossus`, `Mothership`, `SiegeTankSieged`, `SiegeTank`, `VikingAssault`, `VikingFighter`, `Marauder`, `Thor`, `Medivac`, `Battlecruiser`, `Stalker`, `Carrier`, `VoidRay`, `WarpPrism`, `Immortal`, `Overlord`, `Ultralisk`, `Roach`, `Infestor`, `Corruptor`, `BroodLord`, `RoachBurrowed`, `InfestorBurrowed`, `Overseer`, `UltraliskBurrowed`, `WarpPrismPhasing`, `MothershipCore`, `SwarmHostBurrowedMP`, `SwarmHostMP`, `Oracle`, `Tempest`, `WarHound`, `Viper`, `LurkerMP`, `LurkerMPBurrowed`, `Liberator`, `ThorAP`, `Cyclone`, `Disruptor`, `VoidMPImmortalReviveCorpse`, `GuardianMP`, `DevourerMP`, `DisruptorPhased`, `LiberatorAG`, `HERCPlacement`, `HERC`, `ScoutMP`, `ArbiterMP`, `OverlordTransport`, `OverseerSiegeMode`
- Building members (73): `TechLab`, `Reactor`, `CommandCenter`, `SupplyDepot`, `Refinery`, `Barracks`, `EngineeringBay`, `MissileTurret`, `Bunker`, `SensorTower`, `GhostAcademy`, `Factory`, `Starport`, `Armory`, `FusionCore`, `AutoTurret`, `CommandCenterFlying`, `BarracksTechLab`, `BarracksReactor`, `FactoryTechLab`, `FactoryReactor`, `StarportTechLab`, `StarportReactor`, `FactoryFlying`, `StarportFlying`, `BarracksFlying`, `SupplyDepotLowered`, `Nexus`, `Pylon`, `Assimilator`, `Gateway`, `Forge`, `FleetBeacon`, `TwilightCouncil`, `PhotonCannon`, `Stargate`, `TemplarArchive`, `DarkShrine`, `RoboticsBay`, `RoboticsFacility`, `CyberneticsCore`, `Hatchery`, `Extractor`, `SpawningPool`, `EvolutionChamber`, `HydraliskDen`, `Spire`, `UltraliskCavern`, `InfestationPit`, `NydusNetwork`, `BanelingNest`, `RoachWarren`, `SpineCrawler`, `SporeCrawler`, `Lair`, `Hive`, `GreaterSpire`, `PlanetaryFortress`, `OrbitalCommand`, `WarpGate`, `OrbitalCommandFlying`, `SpineCrawlerUprooted`, `SporeCrawlerUprooted`, `NydusCanal`, `NydusCanalAttacker`, `NydusCanalCreeper`, `LurkerDenMP`, `Elsecaro_Colonist_Hut`, `PylonOvercharged`, `ShieldBattery`, `RefineryRich`, `AssimilatorRich`, `ExtractorRich`
- Ontology-scope relations: 1

### Biological

- Level: `dimension_a`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (73): `InfestorTerran`, `BanelingCocoon`, `Baneling`, `Changeling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `SCV`, `Marine`, `Reaper`, `Ghost`, `Marauder`, `Zealot`, `HighTemplar`, `DarkTemplar`, `Egg`, `Drone`, `Zergling`, `Overlord`, `Hydralisk`, `Mutalisk`, `Ultralisk`, `Roach`, `Infestor`, `Corruptor`, `BroodLordCocoon`, `BroodLord`, `BanelingBurrowed`, `DroneBurrowed`, `HydraliskBurrowed`, `RoachBurrowed`, `ZerglingBurrowed`, `InfestorTerranBurrowed`, `QueenBurrowed`, `Queen`, `InfestorBurrowed`, `OverlordCocoon`, `Overseer`, `UltraliskBurrowed`, `GhostNova`, `InfestedTerransEgg`, `Larva`, `Broodling`, `Adept`, `HellionTank`, `LocustMP`, `SwarmHostBurrowedMP`, `SwarmHostMP`, `Viper`, `LurkerMPEgg`, `LurkerMP`, `LurkerMPBurrowed`, `RavagerCocoon`, `Ravager`, `RavagerBurrowed`, `LocustMPFlying`, `GuardianCocoonMP`, `GuardianMP`, `DevourerCocoonMP`, `DevourerMP`, `DefilerMPBurrowed`, `DefilerMP`, `AdeptPhaseShift`, `HERCPlacement`, `HERC`, `Replicant`, `ScourgeMP`, `QueenMP`, `TransportOverlordCocoon`, `OverlordTransport`, `OverseerSiegeMode`
- Building members (26): `Hatchery`, `CreepTumor`, `Extractor`, `SpawningPool`, `EvolutionChamber`, `HydraliskDen`, `Spire`, `UltraliskCavern`, `InfestationPit`, `NydusNetwork`, `BanelingNest`, `RoachWarren`, `SpineCrawler`, `SporeCrawler`, `Lair`, `Hive`, `GreaterSpire`, `CreepTumorBurrowed`, `CreepTumorQueen`, `SpineCrawlerUprooted`, `SporeCrawlerUprooted`, `NydusCanal`, `NydusCanalAttacker`, `NydusCanalCreeper`, `LurkerDenMP`, `ExtractorRich`
- Ontology-scope relations: 0

### CapitalShips

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (6): `Mothership`, `Battlecruiser`, `BroodLord`, `Tempest`, `GuardianMP`, `DevourerMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Detectors

- Level: `dimension_a`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (5): `Raven`, `Observer`, `Overseer`, `ObserverSiegeMode`, `OverseerSiegeMode`
- Building members (3): `MissileTurret`, `PhotonCannon`, `SporeCrawler`
- Ontology-scope relations: 1

### GroundAttackers

- Level: `dimension_a`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (59): `Colossus`, `InfestorTerran`, `Baneling`, `Mothership`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `SiegeTankSieged`, `SiegeTank`, `VikingAssault`, `SCV`, `Marine`, `Reaper`, `Ghost`, `Marauder`, `Thor`, `Hellion`, `Banshee`, `Battlecruiser`, `Zealot`, `Stalker`, `HighTemplar`, `DarkTemplar`, `Sentry`, `VoidRay`, `Immortal`, `Probe`, `Interceptor`, `Drone`, `Zergling`, `Hydralisk`, `Mutalisk`, `Ultralisk`, `Roach`, `BroodLord`, `Queen`, `Archon`, `GhostNova`, `Broodling`, `Adept`, `HellionTank`, `MothershipCore`, `LocustMP`, `Oracle`, `Tempest`, `WarHound`, `LurkerMP`, `LurkerMPBurrowed`, `Ravager`, `ThorAP`, `Cyclone`, `GuardianMP`, `LiberatorAG`, `HERCPlacement`, `HERC`, `ScoutMP`, `ArbiterMP`
- Building members (5): `AutoTurret`, `PhotonCannon`, `SpineCrawler`, `PlanetaryFortress`, `NydusCanalAttacker`
- Ontology-scope relations: 0

### GroundUnits

- Level: `dimension_a`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (80): `Colossus`, `InfestorTerran`, `BanelingCocoon`, `Baneling`, `Changeling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `SiegeTankSieged`, `SiegeTank`, `VikingAssault`, `SCV`, `Marine`, `Reaper`, `Ghost`, `Marauder`, `Thor`, `Hellion`, `Zealot`, `Stalker`, `HighTemplar`, `DarkTemplar`, `Sentry`, `Immortal`, `Probe`, `Egg`, `Drone`, `Zergling`, `Hydralisk`, `Ultralisk`, `Roach`, `Infestor`, `BanelingBurrowed`, `DroneBurrowed`, `HydraliskBurrowed`, `RoachBurrowed`, `ZerglingBurrowed`, `InfestorTerranBurrowed`, `QueenBurrowed`, `Queen`, `InfestorBurrowed`, `UltraliskBurrowed`, `Archon`, `GhostNova`, `InfestedTerransEgg`, `Larva`, `MULE`, `Broodling`, `Adept`, `InfestedTerransEggPlacement`, `HellionTank`, `LocustMP`, `SwarmHostBurrowedMP`, `SwarmHostMP`, `WarHound`, `WidowMine`, `WidowMineBurrowed`, `LurkerMPEgg`, `LurkerMP`, `LurkerMPBurrowed`, `IceProtossCrates`, `ProtossCrates`, `RavagerCocoon`, `Ravager`, `RavagerBurrowed`, `ThorAP`, `Cyclone`, `Disruptor`, `VoidMPImmortalReviveCorpse`, `DefilerMPBurrowed`, `DefilerMP`, `DisruptorPhased`, `AdeptPhaseShift`, `ThorAALance`, `HERCPlacement`, `HERC`, `Replicant`, `Viking`
- Building members (73): `TechLab`, `Reactor`, `CommandCenter`, `SupplyDepot`, `Refinery`, `Barracks`, `EngineeringBay`, `MissileTurret`, `Bunker`, `SensorTower`, `GhostAcademy`, `Factory`, `Starport`, `Armory`, `FusionCore`, `AutoTurret`, `BarracksTechLab`, `BarracksReactor`, `FactoryTechLab`, `FactoryReactor`, `StarportTechLab`, `StarportReactor`, `SupplyDepotLowered`, `Nexus`, `Pylon`, `Assimilator`, `Gateway`, `Forge`, `FleetBeacon`, `TwilightCouncil`, `PhotonCannon`, `Stargate`, `TemplarArchive`, `DarkShrine`, `RoboticsBay`, `RoboticsFacility`, `CyberneticsCore`, `Hatchery`, `CreepTumor`, `Extractor`, `SpawningPool`, `EvolutionChamber`, `HydraliskDen`, `Spire`, `UltraliskCavern`, `InfestationPit`, `NydusNetwork`, `BanelingNest`, `RoachWarren`, `SpineCrawler`, `SporeCrawler`, `Lair`, `Hive`, `GreaterSpire`, `PlanetaryFortress`, `OrbitalCommand`, `WarpGate`, `CreepTumorBurrowed`, `CreepTumorQueen`, `SpineCrawlerUprooted`, `SporeCrawlerUprooted`, `NydusCanal`, `NydusCanalAttacker`, `NydusCanalCreeper`, `LurkerDenMP`, `ResourceBlocker`, `OracleStasisTrap`, `Elsecaro_Colonist_Hut`, `PylonOvercharged`, `ShieldBattery`, `RefineryRich`, `AssimilatorRich`, `ExtractorRich`
- Ontology-scope relations: 2

### Harassers

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (15): `InfestorTerran`, `Baneling`, `VikingAssault`, `VikingFighter`, `Marine`, `Reaper`, `Banshee`, `Battlecruiser`, `Zealot`, `Stalker`, `DarkTemplar`, `Probe`, `Zergling`, `Mutalisk`, `Adept`
- Building members (0): (none)
- Ontology-scope relations: 0

### Heroic

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (1): `Mothership`
- Building members (0): (none)
- Ontology-scope relations: 0

### Light

- Level: `dimension_a`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (42): `InfestorTerran`, `Changeling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `SCV`, `Marine`, `Reaper`, `Hellion`, `Banshee`, `Raven`, `Zealot`, `HighTemplar`, `DarkTemplar`, `Phoenix`, `Observer`, `Probe`, `Interceptor`, `Drone`, `Zergling`, `Hydralisk`, `Mutalisk`, `DroneBurrowed`, `HydraliskBurrowed`, `ZerglingBurrowed`, `InfestorTerranBurrowed`, `Larva`, `MULE`, `Broodling`, `Adept`, `HellionTank`, `LocustMP`, `WidowMine`, `WidowMineBurrowed`, `LocustMPFlying`, `AdeptPhaseShift`, `Replicant`, `CorsairMP`, `ScourgeMP`, `ObserverSiegeMode`
- Building members (7): `PointDefenseDrone`, `CreepTumor`, `CreepTumorBurrowed`, `CreepTumorQueen`, `OracleStasisTrap`, `BypassArmorDrone`, `RavenRepairDrone`
- Ontology-scope relations: 0

### Massive

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (16): `Colossus`, `Mothership`, `Thor`, `Battlecruiser`, `Carrier`, `Ultralisk`, `BroodLordCocoon`, `BroodLord`, `UltraliskBurrowed`, `Archon`, `Tempest`, `ThorAP`, `GuardianCocoonMP`, `GuardianMP`, `DevourerCocoonMP`, `DevourerMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Mechanical

- Level: `dimension_a`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (43): `Colossus`, `Mothership`, `SiegeTankSieged`, `SiegeTank`, `VikingAssault`, `VikingFighter`, `SCV`, `Thor`, `Hellion`, `Medivac`, `Banshee`, `Raven`, `Battlecruiser`, `Stalker`, `Sentry`, `Phoenix`, `Carrier`, `VoidRay`, `WarpPrism`, `Observer`, `Immortal`, `Probe`, `Interceptor`, `WarpPrismPhasing`, `MULE`, `HellionTank`, `MothershipCore`, `Oracle`, `Tempest`, `WarHound`, `WidowMine`, `WidowMineBurrowed`, `Liberator`, `ThorAP`, `Cyclone`, `Disruptor`, `VoidMPImmortalReviveCorpse`, `DisruptorPhased`, `LiberatorAG`, `CorsairMP`, `ScoutMP`, `ArbiterMP`, `ObserverSiegeMode`
- Building members (35): `TechLab`, `Reactor`, `PointDefenseDrone`, `CommandCenter`, `SupplyDepot`, `Refinery`, `Barracks`, `EngineeringBay`, `MissileTurret`, `Bunker`, `SensorTower`, `GhostAcademy`, `Factory`, `Starport`, `Armory`, `FusionCore`, `AutoTurret`, `CommandCenterFlying`, `BarracksTechLab`, `BarracksReactor`, `FactoryTechLab`, `FactoryReactor`, `StarportTechLab`, `StarportReactor`, `FactoryFlying`, `StarportFlying`, `BarracksFlying`, `SupplyDepotLowered`, `PlanetaryFortress`, `OrbitalCommand`, `OrbitalCommandFlying`, `Elsecaro_Colonist_Hut`, `BypassArmorDrone`, `RavenRepairDrone`, `RefineryRich`
- Ontology-scope relations: 0

### MeleeUnits

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (12): `ChangelingZealot`, `ChangelingZerglingWings`, `ChangelingZergling`, `SCV`, `Zealot`, `DarkTemplar`, `Probe`, `Drone`, `Zergling`, `Ultralisk`, `Broodling`, `ScourgeMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Psionic

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (18): `Mothership`, `Ghost`, `HighTemplar`, `DarkTemplar`, `Sentry`, `WarpPrism`, `Infestor`, `QueenBurrowed`, `Queen`, `InfestorBurrowed`, `WarpPrismPhasing`, `Archon`, `GhostNova`, `MothershipCore`, `Oracle`, `Viper`, `DefilerMPBurrowed`, `DefilerMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### RangedUnits

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (48): `Colossus`, `InfestorTerran`, `Mothership`, `ChangelingMarineShield`, `ChangelingMarine`, `SiegeTankSieged`, `SiegeTank`, `VikingAssault`, `VikingFighter`, `Marine`, `Reaper`, `Ghost`, `Marauder`, `Thor`, `Hellion`, `Banshee`, `Stalker`, `HighTemplar`, `Phoenix`, `Immortal`, `Interceptor`, `Hydralisk`, `Mutalisk`, `Roach`, `Corruptor`, `BroodLord`, `Queen`, `Archon`, `GhostNova`, `Adept`, `HellionTank`, `MothershipCore`, `LocustMP`, `Tempest`, `WarHound`, `LurkerMPBurrowed`, `Ravager`, `Liberator`, `ThorAP`, `Cyclone`, `GuardianMP`, `DevourerMP`, `LiberatorAG`, `HERCPlacement`, `HERC`, `CorsairMP`, `ScoutMP`, `ArbiterMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Scouts

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (19): `Changeling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `VikingFighter`, `Reaper`, `Hellion`, `Sentry`, `Phoenix`, `Observer`, `Probe`, `Zergling`, `Mutalisk`, `Overseer`, `Oracle`, `ObserverSiegeMode`, `OverseerSiegeMode`
- Building members (0): (none)
- Ontology-scope relations: 0

### Spellcasters

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (21): `Ghost`, `Medivac`, `Banshee`, `Raven`, `HighTemplar`, `Sentry`, `Phoenix`, `Infestor`, `QueenBurrowed`, `Queen`, `InfestorBurrowed`, `Overseer`, `GhostNova`, `MothershipCore`, `Oracle`, `Viper`, `DefilerMPBurrowed`, `DefilerMP`, `ArbiterMP`, `QueenMP`, `OverseerSiegeMode`
- Building members (0): (none)
- Ontology-scope relations: 0

### SplashDamageDealers

- Level: `dimension_a`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (19): `Colossus`, `Baneling`, `Thor`, `Hellion`, `Raven`, `HighTemplar`, `Ultralisk`, `BanelingBurrowed`, `UltraliskBurrowed`, `Archon`, `HellionTank`, `WidowMine`, `WidowMineBurrowed`, `LurkerMP`, `LurkerMPBurrowed`, `Liberator`, `ThorAP`, `Disruptor`, `LiberatorAG`
- Building members (1): `PlanetaryFortress`
- Ontology-scope relations: 0

### StaticDefenses

- Level: `dimension_a`
- Parents: `Building`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (7): `MissileTurret`, `AutoTurret`, `PhotonCannon`, `SpineCrawler`, `SporeCrawler`, `PlanetaryFortress`, `ShieldBattery`
- Ontology-scope relations: 0

### StealthUnits

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (6): `Ghost`, `Banshee`, `DarkTemplar`, `Observer`, `GhostNova`, `ObserverSiegeMode`
- Building members (0): (none)
- Ontology-scope relations: 0

### Structure

- Level: `dimension_a`
- Parents: `Building`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (81): `TechLab`, `Reactor`, `PointDefenseDrone`, `CommandCenter`, `SupplyDepot`, `Refinery`, `Barracks`, `EngineeringBay`, `MissileTurret`, `Bunker`, `SensorTower`, `GhostAcademy`, `Factory`, `Starport`, `Armory`, `FusionCore`, `AutoTurret`, `CommandCenterFlying`, `BarracksTechLab`, `BarracksReactor`, `FactoryTechLab`, `FactoryReactor`, `StarportTechLab`, `StarportReactor`, `FactoryFlying`, `StarportFlying`, `BarracksFlying`, `SupplyDepotLowered`, `Nexus`, `Pylon`, `Assimilator`, `Gateway`, `Forge`, `FleetBeacon`, `TwilightCouncil`, `PhotonCannon`, `Stargate`, `TemplarArchive`, `DarkShrine`, `RoboticsBay`, `RoboticsFacility`, `CyberneticsCore`, `Hatchery`, `CreepTumor`, `Extractor`, `SpawningPool`, `EvolutionChamber`, `HydraliskDen`, `Spire`, `UltraliskCavern`, `InfestationPit`, `NydusNetwork`, `BanelingNest`, `RoachWarren`, `SpineCrawler`, `SporeCrawler`, `Lair`, `Hive`, `GreaterSpire`, `PlanetaryFortress`, `OrbitalCommand`, `WarpGate`, `OrbitalCommandFlying`, `CreepTumorBurrowed`, `CreepTumorQueen`, `SpineCrawlerUprooted`, `SporeCrawlerUprooted`, `NydusCanal`, `NydusCanalAttacker`, `NydusCanalCreeper`, `LurkerDenMP`, `ResourceBlocker`, `OracleStasisTrap`, `Elsecaro_Colonist_Hut`, `PylonOvercharged`, `BypassArmorDrone`, `ShieldBattery`, `RavenRepairDrone`, `RefineryRich`, `AssimilatorRich`, `ExtractorRich`
- Ontology-scope relations: 0

### Summoned

- Level: `dimension_a`
- Parents: `Building`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (1): `RavenRepairDrone`
- Ontology-scope relations: 0

### SupportUnits

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (14): `Colossus`, `VikingAssault`, `VikingFighter`, `Ghost`, `Thor`, `Medivac`, `Raven`, `Sentry`, `Archon`, `MothershipCore`, `Oracle`, `Viper`, `ThorAP`, `Disruptor`
- Building members (0): (none)
- Ontology-scope relations: 0

### TimedLifeUnits

- Level: `dimension_a`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (10): `Changeling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `MULE`, `Broodling`, `LocustMP`, `LocustMPFlying`
- Building members (3): `PointDefenseDrone`, `AutoTurret`, `OracleStasisTrap`
- Ontology-scope relations: 0

### TransportUnits

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (4): `Medivac`, `WarpPrism`, `WarpPrismPhasing`, `OverlordTransport`
- Building members (0): (none)
- Ontology-scope relations: 0

### UnitProducingStructures

- Level: `dimension_a`
- Parents: `Building`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (14): `CommandCenter`, `Barracks`, `Factory`, `Starport`, `Nexus`, `Gateway`, `Stargate`, `RoboticsFacility`, `Hatchery`, `Lair`, `Hive`, `PlanetaryFortress`, `OrbitalCommand`, `WarpGate`
- Ontology-scope relations: 0

### Workers

- Level: `dimension_a`
- Parents: `Unit`
- Entity types: `Unit`
- Unit members (3): `SCV`, `Probe`, `Drone`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss

- Level: `race`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (33): `Colossus`, `Mothership`, `Zealot`, `Stalker`, `HighTemplar`, `DarkTemplar`, `Sentry`, `Phoenix`, `Carrier`, `VoidRay`, `WarpPrism`, `Observer`, `Immortal`, `Probe`, `Interceptor`, `WarpPrismPhasing`, `Archon`, `Adept`, `MothershipCore`, `Oracle`, `Tempest`, `IceProtossCrates`, `ProtossCrates`, `Disruptor`, `VoidMPImmortalReviveCorpse`, `DisruptorPhased`, `ReleaseInterceptorsBeacon`, `AdeptPhaseShift`, `Replicant`, `CorsairMP`, `ScoutMP`, `ArbiterMP`, `ObserverSiegeMode`
- Building members (20): `Nexus`, `Pylon`, `Assimilator`, `Gateway`, `Forge`, `FleetBeacon`, `TwilightCouncil`, `PhotonCannon`, `Stargate`, `TemplarArchive`, `DarkShrine`, `RoboticsBay`, `RoboticsFacility`, `CyberneticsCore`, `WarpGate`, `ResourceBlocker`, `OracleStasisTrap`, `PylonOvercharged`, `ShieldBattery`, `AssimilatorRich`
- Ontology-scope relations: 0

### Terran

- Level: `race`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (31): `SiegeTankSieged`, `SiegeTank`, `VikingAssault`, `VikingFighter`, `SCV`, `Marine`, `Reaper`, `Ghost`, `Marauder`, `Thor`, `Hellion`, `Medivac`, `Banshee`, `Raven`, `Battlecruiser`, `Nuke`, `GhostNova`, `MULE`, `HellionTank`, `WarHound`, `WidowMine`, `WidowMineBurrowed`, `TowerMine`, `Liberator`, `ThorAP`, `Cyclone`, `LiberatorAG`, `ThorAALance`, `HERCPlacement`, `HERC`, `Viking`
- Building members (35): `TechLab`, `Reactor`, `PointDefenseDrone`, `CommandCenter`, `SupplyDepot`, `Refinery`, `Barracks`, `EngineeringBay`, `MissileTurret`, `Bunker`, `SensorTower`, `GhostAcademy`, `Factory`, `Starport`, `Armory`, `FusionCore`, `AutoTurret`, `CommandCenterFlying`, `BarracksTechLab`, `BarracksReactor`, `FactoryTechLab`, `FactoryReactor`, `StarportTechLab`, `StarportReactor`, `FactoryFlying`, `StarportFlying`, `BarracksFlying`, `SupplyDepotLowered`, `PlanetaryFortress`, `OrbitalCommand`, `OrbitalCommandFlying`, `Elsecaro_Colonist_Hut`, `BypassArmorDrone`, `RavenRepairDrone`, `RefineryRich`
- Ontology-scope relations: 0

### Zerg

- Level: `race`
- Parents: `Building`, `Unit`
- Entity types: `Building`, `Unit`
- Unit members (59): `InfestorTerran`, `BanelingCocoon`, `Baneling`, `Changeling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `Egg`, `Drone`, `Zergling`, `Overlord`, `Hydralisk`, `Mutalisk`, `Ultralisk`, `Roach`, `Infestor`, `Corruptor`, `BroodLordCocoon`, `BroodLord`, `BanelingBurrowed`, `DroneBurrowed`, `HydraliskBurrowed`, `RoachBurrowed`, `ZerglingBurrowed`, `InfestorTerranBurrowed`, `QueenBurrowed`, `Queen`, `InfestorBurrowed`, `OverlordCocoon`, `Overseer`, `UltraliskBurrowed`, `InfestedTerransEgg`, `Larva`, `Broodling`, `InfestedTerransEggPlacement`, `LocustMP`, `SwarmHostBurrowedMP`, `SwarmHostMP`, `Viper`, `LurkerMPEgg`, `LurkerMP`, `LurkerMPBurrowed`, `RavagerCocoon`, `Ravager`, `RavagerBurrowed`, `LocustMPFlying`, `GuardianCocoonMP`, `GuardianMP`, `DevourerCocoonMP`, `DevourerMP`, `DefilerMPBurrowed`, `DefilerMP`, `ScourgeMP`, `QueenMP`, `TransportOverlordCocoon`, `OverlordTransport`, `OverseerSiegeMode`
- Building members (26): `Hatchery`, `CreepTumor`, `Extractor`, `SpawningPool`, `EvolutionChamber`, `HydraliskDen`, `Spire`, `UltraliskCavern`, `InfestationPit`, `NydusNetwork`, `BanelingNest`, `RoachWarren`, `SpineCrawler`, `SporeCrawler`, `Lair`, `Hive`, `GreaterSpire`, `CreepTumorBurrowed`, `CreepTumorQueen`, `SpineCrawlerUprooted`, `SporeCrawlerUprooted`, `NydusCanal`, `NydusCanalAttacker`, `NydusCanalCreeper`, `LurkerDenMP`, `ExtractorRich`
- Ontology-scope relations: 0

### Protoss_AirAttackers

- Level: `secondary`
- Parents: `Protoss`, `AirAttackers`
- Entity types: `Building`, `Unit`
- Unit members (10): `Mothership`, `Stalker`, `Phoenix`, `VoidRay`, `Interceptor`, `Archon`, `Tempest`, `CorsairMP`, `ScoutMP`, `ArbiterMP`
- Building members (1): `PhotonCannon`
- Ontology-scope relations: 0

### Protoss_AirUnits

- Level: `secondary`
- Parents: `Protoss`, `AirUnits`
- Entity types: `Unit`
- Unit members (16): `Mothership`, `Phoenix`, `Carrier`, `VoidRay`, `WarpPrism`, `Observer`, `Interceptor`, `WarpPrismPhasing`, `MothershipCore`, `Oracle`, `Tempest`, `ReleaseInterceptorsBeacon`, `CorsairMP`, `ScoutMP`, `ArbiterMP`, `ObserverSiegeMode`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_Armored

- Level: `secondary`
- Parents: `Protoss`, `Armored`
- Entity types: `Building`, `Unit`
- Unit members (16): `Colossus`, `Mothership`, `Stalker`, `Carrier`, `VoidRay`, `WarpPrism`, `Immortal`, `WarpPrismPhasing`, `MothershipCore`, `Oracle`, `Tempest`, `Disruptor`, `VoidMPImmortalReviveCorpse`, `DisruptorPhased`, `ScoutMP`, `ArbiterMP`
- Building members (18): `Nexus`, `Pylon`, `Assimilator`, `Gateway`, `Forge`, `FleetBeacon`, `TwilightCouncil`, `PhotonCannon`, `Stargate`, `TemplarArchive`, `DarkShrine`, `RoboticsBay`, `RoboticsFacility`, `CyberneticsCore`, `WarpGate`, `PylonOvercharged`, `ShieldBattery`, `AssimilatorRich`
- Ontology-scope relations: 0

### Protoss_Biological

- Level: `secondary`
- Parents: `Protoss`, `Biological`
- Entity types: `Unit`
- Unit members (6): `Zealot`, `HighTemplar`, `DarkTemplar`, `Adept`, `AdeptPhaseShift`, `Replicant`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_CapitalShips

- Level: `secondary`
- Parents: `Protoss`, `CapitalShips`
- Entity types: `Unit`
- Unit members (2): `Mothership`, `Tempest`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_Detectors

- Level: `secondary`
- Parents: `Protoss`, `Detectors`
- Entity types: `Building`, `Unit`
- Unit members (2): `Observer`, `ObserverSiegeMode`
- Building members (1): `PhotonCannon`
- Ontology-scope relations: 0

### Protoss_GroundAttackers

- Level: `secondary`
- Parents: `Protoss`, `GroundAttackers`
- Entity types: `Building`, `Unit`
- Unit members (18): `Colossus`, `Mothership`, `Zealot`, `Stalker`, `HighTemplar`, `DarkTemplar`, `Sentry`, `VoidRay`, `Immortal`, `Probe`, `Interceptor`, `Archon`, `Adept`, `MothershipCore`, `Oracle`, `Tempest`, `ScoutMP`, `ArbiterMP`
- Building members (1): `PhotonCannon`
- Ontology-scope relations: 0

### Protoss_GroundUnits

- Level: `secondary`
- Parents: `Protoss`, `GroundUnits`
- Entity types: `Building`, `Unit`
- Unit members (17): `Colossus`, `Zealot`, `Stalker`, `HighTemplar`, `DarkTemplar`, `Sentry`, `Immortal`, `Probe`, `Archon`, `Adept`, `IceProtossCrates`, `ProtossCrates`, `Disruptor`, `VoidMPImmortalReviveCorpse`, `DisruptorPhased`, `AdeptPhaseShift`, `Replicant`
- Building members (20): `Nexus`, `Pylon`, `Assimilator`, `Gateway`, `Forge`, `FleetBeacon`, `TwilightCouncil`, `PhotonCannon`, `Stargate`, `TemplarArchive`, `DarkShrine`, `RoboticsBay`, `RoboticsFacility`, `CyberneticsCore`, `WarpGate`, `ResourceBlocker`, `OracleStasisTrap`, `PylonOvercharged`, `ShieldBattery`, `AssimilatorRich`
- Ontology-scope relations: 0

### Protoss_Harassers

- Level: `secondary`
- Parents: `Protoss`, `Harassers`
- Entity types: `Unit`
- Unit members (5): `Zealot`, `Stalker`, `DarkTemplar`, `Probe`, `Adept`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_Heroic

- Level: `secondary`
- Parents: `Protoss`, `Heroic`
- Entity types: `Unit`
- Unit members (1): `Mothership`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_Light

- Level: `secondary`
- Parents: `Protoss`, `Light`
- Entity types: `Building`, `Unit`
- Unit members (12): `Zealot`, `HighTemplar`, `DarkTemplar`, `Phoenix`, `Observer`, `Probe`, `Interceptor`, `Adept`, `AdeptPhaseShift`, `Replicant`, `CorsairMP`, `ObserverSiegeMode`
- Building members (1): `OracleStasisTrap`
- Ontology-scope relations: 0

### Protoss_Massive

- Level: `secondary`
- Parents: `Protoss`, `Massive`
- Entity types: `Unit`
- Unit members (5): `Colossus`, `Mothership`, `Carrier`, `Archon`, `Tempest`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_Mechanical

- Level: `secondary`
- Parents: `Protoss`, `Mechanical`
- Entity types: `Unit`
- Unit members (23): `Colossus`, `Mothership`, `Stalker`, `Sentry`, `Phoenix`, `Carrier`, `VoidRay`, `WarpPrism`, `Observer`, `Immortal`, `Probe`, `Interceptor`, `WarpPrismPhasing`, `MothershipCore`, `Oracle`, `Tempest`, `Disruptor`, `VoidMPImmortalReviveCorpse`, `DisruptorPhased`, `CorsairMP`, `ScoutMP`, `ArbiterMP`, `ObserverSiegeMode`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_MeleeUnits

- Level: `secondary`
- Parents: `Protoss`, `MeleeUnits`
- Entity types: `Unit`
- Unit members (3): `Zealot`, `DarkTemplar`, `Probe`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_Psionic

- Level: `secondary`
- Parents: `Protoss`, `Psionic`
- Entity types: `Unit`
- Unit members (9): `Mothership`, `HighTemplar`, `DarkTemplar`, `Sentry`, `WarpPrism`, `WarpPrismPhasing`, `Archon`, `MothershipCore`, `Oracle`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_RangedUnits

- Level: `secondary`
- Parents: `Protoss`, `RangedUnits`
- Entity types: `Unit`
- Unit members (14): `Colossus`, `Mothership`, `Stalker`, `HighTemplar`, `Phoenix`, `Immortal`, `Interceptor`, `Archon`, `Adept`, `MothershipCore`, `Tempest`, `CorsairMP`, `ScoutMP`, `ArbiterMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_Scouts

- Level: `secondary`
- Parents: `Protoss`, `Scouts`
- Entity types: `Unit`
- Unit members (6): `Sentry`, `Phoenix`, `Observer`, `Probe`, `Oracle`, `ObserverSiegeMode`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_Spellcasters

- Level: `secondary`
- Parents: `Protoss`, `Spellcasters`
- Entity types: `Unit`
- Unit members (6): `HighTemplar`, `Sentry`, `Phoenix`, `MothershipCore`, `Oracle`, `ArbiterMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_SplashDamageDealers

- Level: `secondary`
- Parents: `Protoss`, `SplashDamageDealers`
- Entity types: `Unit`
- Unit members (4): `Colossus`, `HighTemplar`, `Archon`, `Disruptor`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_StaticDefenses

- Level: `secondary`
- Parents: `Protoss`, `StaticDefenses`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (2): `PhotonCannon`, `ShieldBattery`
- Ontology-scope relations: 0

### Protoss_StealthUnits

- Level: `secondary`
- Parents: `Protoss`, `StealthUnits`
- Entity types: `Unit`
- Unit members (3): `DarkTemplar`, `Observer`, `ObserverSiegeMode`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_Structure

- Level: `secondary`
- Parents: `Protoss`, `Structure`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (20): `Nexus`, `Pylon`, `Assimilator`, `Gateway`, `Forge`, `FleetBeacon`, `TwilightCouncil`, `PhotonCannon`, `Stargate`, `TemplarArchive`, `DarkShrine`, `RoboticsBay`, `RoboticsFacility`, `CyberneticsCore`, `WarpGate`, `ResourceBlocker`, `OracleStasisTrap`, `PylonOvercharged`, `ShieldBattery`, `AssimilatorRich`
- Ontology-scope relations: 0

### Protoss_SupportUnits

- Level: `secondary`
- Parents: `Protoss`, `SupportUnits`
- Entity types: `Unit`
- Unit members (6): `Colossus`, `Sentry`, `Archon`, `MothershipCore`, `Oracle`, `Disruptor`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_TimedLifeUnits

- Level: `secondary`
- Parents: `Protoss`, `TimedLifeUnits`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (1): `OracleStasisTrap`
- Ontology-scope relations: 0

### Protoss_TransportUnits

- Level: `secondary`
- Parents: `Protoss`, `TransportUnits`
- Entity types: `Unit`
- Unit members (2): `WarpPrism`, `WarpPrismPhasing`
- Building members (0): (none)
- Ontology-scope relations: 0

### Protoss_UnitProducingStructures

- Level: `secondary`
- Parents: `Protoss`, `UnitProducingStructures`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (5): `Nexus`, `Gateway`, `Stargate`, `RoboticsFacility`, `WarpGate`
- Ontology-scope relations: 0

### Protoss_Workers

- Level: `secondary`
- Parents: `Protoss`, `Workers`
- Entity types: `Unit`
- Unit members (1): `Probe`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_AirAttackers

- Level: `secondary`
- Parents: `Terran`, `AirAttackers`
- Entity types: `Building`, `Unit`
- Unit members (10): `VikingFighter`, `Marine`, `Ghost`, `Thor`, `Battlecruiser`, `GhostNova`, `WidowMineBurrowed`, `Liberator`, `ThorAP`, `Cyclone`
- Building members (2): `MissileTurret`, `AutoTurret`
- Ontology-scope relations: 0

### Terran_AirUnits

- Level: `secondary`
- Parents: `Terran`, `AirUnits`
- Entity types: `Building`, `Unit`
- Unit members (9): `VikingFighter`, `Medivac`, `Banshee`, `Raven`, `Battlecruiser`, `Nuke`, `TowerMine`, `Liberator`, `LiberatorAG`
- Building members (8): `PointDefenseDrone`, `CommandCenterFlying`, `FactoryFlying`, `StarportFlying`, `BarracksFlying`, `OrbitalCommandFlying`, `BypassArmorDrone`, `RavenRepairDrone`
- Ontology-scope relations: 0

### Terran_Armored

- Level: `secondary`
- Parents: `Terran`, `Armored`
- Entity types: `Building`, `Unit`
- Unit members (15): `SiegeTankSieged`, `SiegeTank`, `VikingAssault`, `VikingFighter`, `Marauder`, `Thor`, `Medivac`, `Battlecruiser`, `WarHound`, `Liberator`, `ThorAP`, `Cyclone`, `LiberatorAG`, `HERCPlacement`, `HERC`
- Building members (32): `TechLab`, `Reactor`, `CommandCenter`, `SupplyDepot`, `Refinery`, `Barracks`, `EngineeringBay`, `MissileTurret`, `Bunker`, `SensorTower`, `GhostAcademy`, `Factory`, `Starport`, `Armory`, `FusionCore`, `AutoTurret`, `CommandCenterFlying`, `BarracksTechLab`, `BarracksReactor`, `FactoryTechLab`, `FactoryReactor`, `StarportTechLab`, `StarportReactor`, `FactoryFlying`, `StarportFlying`, `BarracksFlying`, `SupplyDepotLowered`, `PlanetaryFortress`, `OrbitalCommand`, `OrbitalCommandFlying`, `Elsecaro_Colonist_Hut`, `RefineryRich`
- Ontology-scope relations: 0

### Terran_Biological

- Level: `secondary`
- Parents: `Terran`, `Biological`
- Entity types: `Unit`
- Unit members (9): `SCV`, `Marine`, `Reaper`, `Ghost`, `Marauder`, `GhostNova`, `HellionTank`, `HERCPlacement`, `HERC`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_CapitalShips

- Level: `secondary`
- Parents: `Terran`, `CapitalShips`
- Entity types: `Unit`
- Unit members (1): `Battlecruiser`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_Detectors

- Level: `secondary`
- Parents: `Terran`, `Detectors`
- Entity types: `Building`, `Unit`
- Unit members (1): `Raven`
- Building members (1): `MissileTurret`
- Ontology-scope relations: 0

### Terran_GroundAttackers

- Level: `secondary`
- Parents: `Terran`, `GroundAttackers`
- Entity types: `Building`, `Unit`
- Unit members (20): `SiegeTankSieged`, `SiegeTank`, `VikingAssault`, `SCV`, `Marine`, `Reaper`, `Ghost`, `Marauder`, `Thor`, `Hellion`, `Banshee`, `Battlecruiser`, `GhostNova`, `HellionTank`, `WarHound`, `ThorAP`, `Cyclone`, `LiberatorAG`, `HERCPlacement`, `HERC`
- Building members (2): `AutoTurret`, `PlanetaryFortress`
- Ontology-scope relations: 0

### Terran_GroundUnits

- Level: `secondary`
- Parents: `Terran`, `GroundUnits`
- Entity types: `Building`, `Unit`
- Unit members (22): `SiegeTankSieged`, `SiegeTank`, `VikingAssault`, `SCV`, `Marine`, `Reaper`, `Ghost`, `Marauder`, `Thor`, `Hellion`, `GhostNova`, `MULE`, `HellionTank`, `WarHound`, `WidowMine`, `WidowMineBurrowed`, `ThorAP`, `Cyclone`, `ThorAALance`, `HERCPlacement`, `HERC`, `Viking`
- Building members (27): `TechLab`, `Reactor`, `CommandCenter`, `SupplyDepot`, `Refinery`, `Barracks`, `EngineeringBay`, `MissileTurret`, `Bunker`, `SensorTower`, `GhostAcademy`, `Factory`, `Starport`, `Armory`, `FusionCore`, `AutoTurret`, `BarracksTechLab`, `BarracksReactor`, `FactoryTechLab`, `FactoryReactor`, `StarportTechLab`, `StarportReactor`, `SupplyDepotLowered`, `PlanetaryFortress`, `OrbitalCommand`, `Elsecaro_Colonist_Hut`, `RefineryRich`
- Ontology-scope relations: 0

### Terran_Harassers

- Level: `secondary`
- Parents: `Terran`, `Harassers`
- Entity types: `Unit`
- Unit members (6): `VikingAssault`, `VikingFighter`, `Marine`, `Reaper`, `Banshee`, `Battlecruiser`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_Light

- Level: `secondary`
- Parents: `Terran`, `Light`
- Entity types: `Building`, `Unit`
- Unit members (10): `SCV`, `Marine`, `Reaper`, `Hellion`, `Banshee`, `Raven`, `MULE`, `HellionTank`, `WidowMine`, `WidowMineBurrowed`
- Building members (3): `PointDefenseDrone`, `BypassArmorDrone`, `RavenRepairDrone`
- Ontology-scope relations: 0

### Terran_Massive

- Level: `secondary`
- Parents: `Terran`, `Massive`
- Entity types: `Unit`
- Unit members (3): `Thor`, `Battlecruiser`, `ThorAP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_Mechanical

- Level: `secondary`
- Parents: `Terran`, `Mechanical`
- Entity types: `Building`, `Unit`
- Unit members (20): `SiegeTankSieged`, `SiegeTank`, `VikingAssault`, `VikingFighter`, `SCV`, `Thor`, `Hellion`, `Medivac`, `Banshee`, `Raven`, `Battlecruiser`, `MULE`, `HellionTank`, `WarHound`, `WidowMine`, `WidowMineBurrowed`, `Liberator`, `ThorAP`, `Cyclone`, `LiberatorAG`
- Building members (35): `TechLab`, `Reactor`, `PointDefenseDrone`, `CommandCenter`, `SupplyDepot`, `Refinery`, `Barracks`, `EngineeringBay`, `MissileTurret`, `Bunker`, `SensorTower`, `GhostAcademy`, `Factory`, `Starport`, `Armory`, `FusionCore`, `AutoTurret`, `CommandCenterFlying`, `BarracksTechLab`, `BarracksReactor`, `FactoryTechLab`, `FactoryReactor`, `StarportTechLab`, `StarportReactor`, `FactoryFlying`, `StarportFlying`, `BarracksFlying`, `SupplyDepotLowered`, `PlanetaryFortress`, `OrbitalCommand`, `OrbitalCommandFlying`, `Elsecaro_Colonist_Hut`, `BypassArmorDrone`, `RavenRepairDrone`, `RefineryRich`
- Ontology-scope relations: 0

### Terran_MeleeUnits

- Level: `secondary`
- Parents: `Terran`, `MeleeUnits`
- Entity types: `Unit`
- Unit members (1): `SCV`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_Psionic

- Level: `secondary`
- Parents: `Terran`, `Psionic`
- Entity types: `Unit`
- Unit members (2): `Ghost`, `GhostNova`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_RangedUnits

- Level: `secondary`
- Parents: `Terran`, `RangedUnits`
- Entity types: `Unit`
- Unit members (20): `SiegeTankSieged`, `SiegeTank`, `VikingAssault`, `VikingFighter`, `Marine`, `Reaper`, `Ghost`, `Marauder`, `Thor`, `Hellion`, `Banshee`, `GhostNova`, `HellionTank`, `WarHound`, `Liberator`, `ThorAP`, `Cyclone`, `LiberatorAG`, `HERCPlacement`, `HERC`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_Scouts

- Level: `secondary`
- Parents: `Terran`, `Scouts`
- Entity types: `Unit`
- Unit members (3): `VikingFighter`, `Reaper`, `Hellion`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_Spellcasters

- Level: `secondary`
- Parents: `Terran`, `Spellcasters`
- Entity types: `Unit`
- Unit members (5): `Ghost`, `Medivac`, `Banshee`, `Raven`, `GhostNova`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_SplashDamageDealers

- Level: `secondary`
- Parents: `Terran`, `SplashDamageDealers`
- Entity types: `Building`, `Unit`
- Unit members (9): `Thor`, `Hellion`, `Raven`, `HellionTank`, `WidowMine`, `WidowMineBurrowed`, `Liberator`, `ThorAP`, `LiberatorAG`
- Building members (1): `PlanetaryFortress`
- Ontology-scope relations: 0

### Terran_StaticDefenses

- Level: `secondary`
- Parents: `Terran`, `StaticDefenses`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (3): `MissileTurret`, `AutoTurret`, `PlanetaryFortress`
- Ontology-scope relations: 0

### Terran_StealthUnits

- Level: `secondary`
- Parents: `Terran`, `StealthUnits`
- Entity types: `Unit`
- Unit members (3): `Ghost`, `Banshee`, `GhostNova`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_Structure

- Level: `secondary`
- Parents: `Terran`, `Structure`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (35): `TechLab`, `Reactor`, `PointDefenseDrone`, `CommandCenter`, `SupplyDepot`, `Refinery`, `Barracks`, `EngineeringBay`, `MissileTurret`, `Bunker`, `SensorTower`, `GhostAcademy`, `Factory`, `Starport`, `Armory`, `FusionCore`, `AutoTurret`, `CommandCenterFlying`, `BarracksTechLab`, `BarracksReactor`, `FactoryTechLab`, `FactoryReactor`, `StarportTechLab`, `StarportReactor`, `FactoryFlying`, `StarportFlying`, `BarracksFlying`, `SupplyDepotLowered`, `PlanetaryFortress`, `OrbitalCommand`, `OrbitalCommandFlying`, `Elsecaro_Colonist_Hut`, `BypassArmorDrone`, `RavenRepairDrone`, `RefineryRich`
- Ontology-scope relations: 0

### Terran_Summoned

- Level: `secondary`
- Parents: `Terran`, `Summoned`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (1): `RavenRepairDrone`
- Ontology-scope relations: 0

### Terran_SupportUnits

- Level: `secondary`
- Parents: `Terran`, `SupportUnits`
- Entity types: `Unit`
- Unit members (7): `VikingAssault`, `VikingFighter`, `Ghost`, `Thor`, `Medivac`, `Raven`, `ThorAP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_TimedLifeUnits

- Level: `secondary`
- Parents: `Terran`, `TimedLifeUnits`
- Entity types: `Building`, `Unit`
- Unit members (1): `MULE`
- Building members (2): `PointDefenseDrone`, `AutoTurret`
- Ontology-scope relations: 0

### Terran_TransportUnits

- Level: `secondary`
- Parents: `Terran`, `TransportUnits`
- Entity types: `Unit`
- Unit members (1): `Medivac`
- Building members (0): (none)
- Ontology-scope relations: 0

### Terran_UnitProducingStructures

- Level: `secondary`
- Parents: `Terran`, `UnitProducingStructures`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (6): `CommandCenter`, `Barracks`, `Factory`, `Starport`, `PlanetaryFortress`, `OrbitalCommand`
- Ontology-scope relations: 0

### Terran_Workers

- Level: `secondary`
- Parents: `Terran`, `Workers`
- Entity types: `Unit`
- Unit members (1): `SCV`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_AirAttackers

- Level: `secondary`
- Parents: `Zerg`, `AirAttackers`
- Entity types: `Building`, `Unit`
- Unit members (9): `InfestorTerran`, `ChangelingMarineShield`, `ChangelingMarine`, `Hydralisk`, `Mutalisk`, `Corruptor`, `Queen`, `DevourerMP`, `ScourgeMP`
- Building members (2): `SporeCrawler`, `NydusCanalAttacker`
- Ontology-scope relations: 0

### Zerg_AirUnits

- Level: `secondary`
- Parents: `Zerg`, `AirUnits`
- Entity types: `Unit`
- Unit members (18): `Overlord`, `Mutalisk`, `Corruptor`, `BroodLordCocoon`, `BroodLord`, `OverlordCocoon`, `Overseer`, `Viper`, `LocustMPFlying`, `GuardianCocoonMP`, `GuardianMP`, `DevourerCocoonMP`, `DevourerMP`, `ScourgeMP`, `QueenMP`, `TransportOverlordCocoon`, `OverlordTransport`, `OverseerSiegeMode`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_Armored

- Level: `secondary`
- Parents: `Zerg`, `Armored`
- Entity types: `Building`, `Unit`
- Unit members (19): `Overlord`, `Ultralisk`, `Roach`, `Infestor`, `Corruptor`, `BroodLord`, `RoachBurrowed`, `InfestorBurrowed`, `Overseer`, `UltraliskBurrowed`, `SwarmHostBurrowedMP`, `SwarmHostMP`, `Viper`, `LurkerMP`, `LurkerMPBurrowed`, `GuardianMP`, `DevourerMP`, `OverlordTransport`, `OverseerSiegeMode`
- Building members (23): `Hatchery`, `Extractor`, `SpawningPool`, `EvolutionChamber`, `HydraliskDen`, `Spire`, `UltraliskCavern`, `InfestationPit`, `NydusNetwork`, `BanelingNest`, `RoachWarren`, `SpineCrawler`, `SporeCrawler`, `Lair`, `Hive`, `GreaterSpire`, `SpineCrawlerUprooted`, `SporeCrawlerUprooted`, `NydusCanal`, `NydusCanalAttacker`, `NydusCanalCreeper`, `LurkerDenMP`, `ExtractorRich`
- Ontology-scope relations: 0

### Zerg_Biological

- Level: `secondary`
- Parents: `Zerg`, `Biological`
- Entity types: `Building`, `Unit`
- Unit members (58): `InfestorTerran`, `BanelingCocoon`, `Baneling`, `Changeling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `Egg`, `Drone`, `Zergling`, `Overlord`, `Hydralisk`, `Mutalisk`, `Ultralisk`, `Roach`, `Infestor`, `Corruptor`, `BroodLordCocoon`, `BroodLord`, `BanelingBurrowed`, `DroneBurrowed`, `HydraliskBurrowed`, `RoachBurrowed`, `ZerglingBurrowed`, `InfestorTerranBurrowed`, `QueenBurrowed`, `Queen`, `InfestorBurrowed`, `OverlordCocoon`, `Overseer`, `UltraliskBurrowed`, `InfestedTerransEgg`, `Larva`, `Broodling`, `LocustMP`, `SwarmHostBurrowedMP`, `SwarmHostMP`, `Viper`, `LurkerMPEgg`, `LurkerMP`, `LurkerMPBurrowed`, `RavagerCocoon`, `Ravager`, `RavagerBurrowed`, `LocustMPFlying`, `GuardianCocoonMP`, `GuardianMP`, `DevourerCocoonMP`, `DevourerMP`, `DefilerMPBurrowed`, `DefilerMP`, `ScourgeMP`, `QueenMP`, `TransportOverlordCocoon`, `OverlordTransport`, `OverseerSiegeMode`
- Building members (26): `Hatchery`, `CreepTumor`, `Extractor`, `SpawningPool`, `EvolutionChamber`, `HydraliskDen`, `Spire`, `UltraliskCavern`, `InfestationPit`, `NydusNetwork`, `BanelingNest`, `RoachWarren`, `SpineCrawler`, `SporeCrawler`, `Lair`, `Hive`, `GreaterSpire`, `CreepTumorBurrowed`, `CreepTumorQueen`, `SpineCrawlerUprooted`, `SporeCrawlerUprooted`, `NydusCanal`, `NydusCanalAttacker`, `NydusCanalCreeper`, `LurkerDenMP`, `ExtractorRich`
- Ontology-scope relations: 0

### Zerg_CapitalShips

- Level: `secondary`
- Parents: `Zerg`, `CapitalShips`
- Entity types: `Unit`
- Unit members (3): `BroodLord`, `GuardianMP`, `DevourerMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_Detectors

- Level: `secondary`
- Parents: `Zerg`, `Detectors`
- Entity types: `Building`, `Unit`
- Unit members (2): `Overseer`, `OverseerSiegeMode`
- Building members (1): `SporeCrawler`
- Ontology-scope relations: 0

### Zerg_GroundAttackers

- Level: `secondary`
- Parents: `Zerg`, `GroundAttackers`
- Entity types: `Building`, `Unit`
- Unit members (21): `InfestorTerran`, `Baneling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `Drone`, `Zergling`, `Hydralisk`, `Mutalisk`, `Ultralisk`, `Roach`, `BroodLord`, `Queen`, `Broodling`, `LocustMP`, `LurkerMP`, `LurkerMPBurrowed`, `Ravager`, `GuardianMP`
- Building members (2): `SpineCrawler`, `NydusCanalAttacker`
- Ontology-scope relations: 0

### Zerg_GroundUnits

- Level: `secondary`
- Parents: `Zerg`, `GroundUnits`
- Entity types: `Building`, `Unit`
- Unit members (41): `InfestorTerran`, `BanelingCocoon`, `Baneling`, `Changeling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `Egg`, `Drone`, `Zergling`, `Hydralisk`, `Ultralisk`, `Roach`, `Infestor`, `BanelingBurrowed`, `DroneBurrowed`, `HydraliskBurrowed`, `RoachBurrowed`, `ZerglingBurrowed`, `InfestorTerranBurrowed`, `QueenBurrowed`, `Queen`, `InfestorBurrowed`, `UltraliskBurrowed`, `InfestedTerransEgg`, `Larva`, `Broodling`, `InfestedTerransEggPlacement`, `LocustMP`, `SwarmHostBurrowedMP`, `SwarmHostMP`, `LurkerMPEgg`, `LurkerMP`, `LurkerMPBurrowed`, `RavagerCocoon`, `Ravager`, `RavagerBurrowed`, `DefilerMPBurrowed`, `DefilerMP`
- Building members (26): `Hatchery`, `CreepTumor`, `Extractor`, `SpawningPool`, `EvolutionChamber`, `HydraliskDen`, `Spire`, `UltraliskCavern`, `InfestationPit`, `NydusNetwork`, `BanelingNest`, `RoachWarren`, `SpineCrawler`, `SporeCrawler`, `Lair`, `Hive`, `GreaterSpire`, `CreepTumorBurrowed`, `CreepTumorQueen`, `SpineCrawlerUprooted`, `SporeCrawlerUprooted`, `NydusCanal`, `NydusCanalAttacker`, `NydusCanalCreeper`, `LurkerDenMP`, `ExtractorRich`
- Ontology-scope relations: 0

### Zerg_Harassers

- Level: `secondary`
- Parents: `Zerg`, `Harassers`
- Entity types: `Unit`
- Unit members (4): `InfestorTerran`, `Baneling`, `Zergling`, `Mutalisk`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_Light

- Level: `secondary`
- Parents: `Zerg`, `Light`
- Entity types: `Building`, `Unit`
- Unit members (20): `InfestorTerran`, `Changeling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `Drone`, `Zergling`, `Hydralisk`, `Mutalisk`, `DroneBurrowed`, `HydraliskBurrowed`, `ZerglingBurrowed`, `InfestorTerranBurrowed`, `Larva`, `Broodling`, `LocustMP`, `LocustMPFlying`, `ScourgeMP`
- Building members (3): `CreepTumor`, `CreepTumorBurrowed`, `CreepTumorQueen`
- Ontology-scope relations: 0

### Zerg_Massive

- Level: `secondary`
- Parents: `Zerg`, `Massive`
- Entity types: `Unit`
- Unit members (8): `Ultralisk`, `BroodLordCocoon`, `BroodLord`, `UltraliskBurrowed`, `GuardianCocoonMP`, `GuardianMP`, `DevourerCocoonMP`, `DevourerMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_MeleeUnits

- Level: `secondary`
- Parents: `Zerg`, `MeleeUnits`
- Entity types: `Unit`
- Unit members (8): `ChangelingZealot`, `ChangelingZerglingWings`, `ChangelingZergling`, `Drone`, `Zergling`, `Ultralisk`, `Broodling`, `ScourgeMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_Psionic

- Level: `secondary`
- Parents: `Zerg`, `Psionic`
- Entity types: `Unit`
- Unit members (7): `Infestor`, `QueenBurrowed`, `Queen`, `InfestorBurrowed`, `Viper`, `DefilerMPBurrowed`, `DefilerMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_RangedUnits

- Level: `secondary`
- Parents: `Zerg`, `RangedUnits`
- Entity types: `Unit`
- Unit members (14): `InfestorTerran`, `ChangelingMarineShield`, `ChangelingMarine`, `Hydralisk`, `Mutalisk`, `Roach`, `Corruptor`, `BroodLord`, `Queen`, `LocustMP`, `LurkerMPBurrowed`, `Ravager`, `GuardianMP`, `DevourerMP`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_Scouts

- Level: `secondary`
- Parents: `Zerg`, `Scouts`
- Entity types: `Unit`
- Unit members (10): `Changeling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `Zergling`, `Mutalisk`, `Overseer`, `OverseerSiegeMode`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_Spellcasters

- Level: `secondary`
- Parents: `Zerg`, `Spellcasters`
- Entity types: `Unit`
- Unit members (10): `Infestor`, `QueenBurrowed`, `Queen`, `InfestorBurrowed`, `Overseer`, `Viper`, `DefilerMPBurrowed`, `DefilerMP`, `QueenMP`, `OverseerSiegeMode`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_SplashDamageDealers

- Level: `secondary`
- Parents: `Zerg`, `SplashDamageDealers`
- Entity types: `Unit`
- Unit members (6): `Baneling`, `Ultralisk`, `BanelingBurrowed`, `UltraliskBurrowed`, `LurkerMP`, `LurkerMPBurrowed`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_StaticDefenses

- Level: `secondary`
- Parents: `Zerg`, `StaticDefenses`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (2): `SpineCrawler`, `SporeCrawler`
- Ontology-scope relations: 0

### Zerg_Structure

- Level: `secondary`
- Parents: `Zerg`, `Structure`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (26): `Hatchery`, `CreepTumor`, `Extractor`, `SpawningPool`, `EvolutionChamber`, `HydraliskDen`, `Spire`, `UltraliskCavern`, `InfestationPit`, `NydusNetwork`, `BanelingNest`, `RoachWarren`, `SpineCrawler`, `SporeCrawler`, `Lair`, `Hive`, `GreaterSpire`, `CreepTumorBurrowed`, `CreepTumorQueen`, `SpineCrawlerUprooted`, `SporeCrawlerUprooted`, `NydusCanal`, `NydusCanalAttacker`, `NydusCanalCreeper`, `LurkerDenMP`, `ExtractorRich`
- Ontology-scope relations: 0

### Zerg_SupportUnits

- Level: `secondary`
- Parents: `Zerg`, `SupportUnits`
- Entity types: `Unit`
- Unit members (1): `Viper`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_TimedLifeUnits

- Level: `secondary`
- Parents: `Zerg`, `TimedLifeUnits`
- Entity types: `Unit`
- Unit members (9): `Changeling`, `ChangelingZealot`, `ChangelingMarineShield`, `ChangelingMarine`, `ChangelingZerglingWings`, `ChangelingZergling`, `Broodling`, `LocustMP`, `LocustMPFlying`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_TransportUnits

- Level: `secondary`
- Parents: `Zerg`, `TransportUnits`
- Entity types: `Unit`
- Unit members (1): `OverlordTransport`
- Building members (0): (none)
- Ontology-scope relations: 0

### Zerg_UnitProducingStructures

- Level: `secondary`
- Parents: `Zerg`, `UnitProducingStructures`
- Entity types: `Building`
- Unit members (0): (none)
- Building members (3): `Hatchery`, `Lair`, `Hive`
- Ontology-scope relations: 0

### Zerg_Workers

- Level: `secondary`
- Parents: `Zerg`, `Workers`
- Entity types: `Unit`
- Unit members (1): `Drone`
- Building members (0): (none)
- Ontology-scope relations: 0
