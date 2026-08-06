# Crazymotives

A **Fabric mod for Minecraft 26.2** that overhauls minecarts into an actual transport network:
four tiers of cart, five kinds of track, junctions that route by destination, and stations that
can stop a cart travelling at 160 blocks/second.

> **The rule:** a better cart raises how fast you *can* go; better track decides how much of
> that you actually *get*.

## Features

| | |
|---|---|
| **Tiered minecarts** | Wooden (1.0 b/t) · Golden (4.0) · Diamond (6.0) · Netherite (8.0). Vanilla is 0.4 b/t. |
| **Early-game rails** | Wooden Rail (no ore at all, 60% cap) and Copper Powered Rail (80% cap). |
| **High-Speed Rail** | Three blocks wide, glows when powered, unlocks a cart's full ceiling. |
| **Gravel ballast** | Gravel *under* a rail: one layer 65%, two layers 80%. |
| **Junction rails** | Route carts by destination tag or by redstone; they spring back to neutral. |
| **Stations** | Catch, hold and launch carts; report occupancy to a comparator. |
| **In-game manual** | A 29-page book handed to every player on first join. |
| **Config** | `config/crazymotives.json`, plus a Mod Menu screen if Mod Menu is installed. |

## Requirements

- Minecraft **26.2**, Fabric Loader **0.19.3+**, Java **25**
- **[Fabric API](https://modrinth.com/mod/fabric-api)** — required
- **[Mod Menu](https://modrinth.com/mod/modmenu)** — optional, adds the config screen

## Building

```bash
JAVA_HOME=/path/to/jdk25 ./gradlew build
```

The jar lands in `build/libs/`. Before shipping one, always run:

```bash
sh tools/preflight.sh
```

which checks two things that have each broken a release here: that every required mixin is still
registered, and that every `.java` has a matching `.class` in the jar (a *successful* Gradle build
has shipped a jar with missing classes after a corrupted incremental compile). It also runs
`tools/recipe_conflicts.py`, which expands item tags and compares every recipe against all 733
vanilla shaped recipes — that check exists because the wooden minecart originally used the exact
boat recipe, silently making one of the two uncraftable.

## How the speed system works

```
maxSpeed = min( 0.4 × cartTier × trackMultiplier ,   tierCeiling × trackCeilingFraction ,   globalCap )
```

Track bonuses **compete** (`max`) rather than stacking, so gravel under a High-Speed Rail adds
nothing. A rail whose multiplier is **below** 1.0 (wooden, copper) is a hard ceiling on the whole
track instead, so ballast can't rescue a slow rail.

Two separate levers matter: **cart tier controls drag**, **track type controls the cap**. With only
one of them, every track type flattens to the same speed.

### The mixins are load-bearing

`crazymotives.mixins.json` must always contain at least `AbstractMinecartMixin`,
`AbstractMinecartSpeedMixin`, `MinecartBehaviorAccessor`, `NewMinecartBehaviorMixin`,
`OldMinecartBehaviorMixin` and `TierBearingsMixin`. Never remove one to make a build pass —
`preflight.sh` will catch it.

`AbstractMinecartMixin` exists because default 26.2 worlds still use *classic* minecart movement
(`minecart_improvements` ships in `DataPacks.Disabled`), which is hard-capped at 2.0 b/t and
reverses direction on slopes above 1 b/t. The mixin forces modern movement for mod carts only.

## Layout

```
src/main/java/com/crazymotives/
  cart/      tiered minecart entity + items      speed/   ballast, track scanning, the clamp
  block/     high-speed rail                     junction/ switch rails + destination tags
  rails/     wooden + copper powered rails       station/  station block
  guide/     the in-game manual                  mixin/    the six required mixins
docs/        TRAINS.md (train design), MODRINTH_DESCRIPTION.md
tools/       preflight.sh, recipe_conflicts.py, physics simulators + tests
```

## Simulators

`tools/minecart_sim.py` and `minecart_sim_classic.py` reimplement both of Minecraft's minecart
movement systems in Python, so speed changes can be reasoned about without launching the game;
`tools/test_minecart_sim.py` holds 38 assertions pinning them to measured in-game behaviour.
`tools/train_sim.py` covers the (designed, not yet implemented) coupling system in `docs/TRAINS.md`.

Both were audited against the decompiled game source — see `tools/SIM_AUDIT.md`.

## Licence

MIT — see [LICENSE](LICENSE).
