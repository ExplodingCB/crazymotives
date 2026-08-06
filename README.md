# Golden Minecart

A **Fabric mod for Minecraft 26.2** that adds the **Golden Minecart** — a golden
minecart that travels **5x faster** than a normal minecart.

## Features

- 🚂 **Golden Minecart** entity — a custom minecart that reaches 5x the top
  speed of a normal minecart (on rails, off rails, and in water).
- ✨ **Golden look** — golden item + entity textures (recolored from the
  vanilla minecart), no more squinting at gray carts.
- 📦 Works with both minecart movement systems in 26.2: the classic movement
  and the new **"Minecart Improvements"** behavior (it scales the same
  `getMaxSpeed` hook the game rule `max_minecart_speed` feeds).
- 🛤️ **High-Speed Rail** block — a wide, three-blocks-across train track that
  works exactly like a powered rail (redstone powers it, it accelerates carts
  while powered and brakes them while unpowered) but lets **any** minecart run
  at **20x** the normal top speed.
- 🧪 Dispensers can place it, it drops itself when destroyed, and it sits in
  the **Tools & Utilities** creative tab right after the normal Minecart.

## Crafting

Craft it like a normal minecart, but with gold ingots and a diamond in the
middle:

|     |      |     |
|-----|------|-----|
| Gold Ingot | Diamond | Gold Ingot |
| Gold Ingot | Gold Ingot | Gold Ingot |
| - | - | - |

* 6 × Gold Ingot
* 1 × Diamond

## Speed

A normal minecart tops out at **8 blocks/second** (game rule
`max_minecart_speed`, default 8, in the new movement system; 0.4 blocks/tick
in classic movement). The Golden Minecart multiplies that by **5**:

- **40 blocks/second** top speed on rails (new movement system)
- **2.0 blocks/tick** top speed (classic movement)

## High-Speed Rail

A wide train track: wooden ties spanning three blocks with steel rails on top
and a centre guide rail, so a line of them looks like a real railway instead of
a single thin rail.

It **is** a powered rail in every mechanical sense — it needs redstone power
(a lever, a redstone block, a torch...), it chains power to the next
high-speed rails like powered rails do, it accelerates carts while powered,
stops them while unpowered, connects to ordinary rails, is placed on any solid
block and drops itself when broken.

The difference is the speed cap: on a high-speed rail a minecart may travel at
**20x** the normal top speed (8 blocks/tick ≈ 160 blocks/second), and the rail
accelerates hard enough to actually reach it. The multipliers do not stack —
a Golden Minecart runs at 20x on a high-speed rail and at its usual 5x
everywhere else.

Crafting (**64 rails per craft**):

|     |      |     |
|-----|------|-----|
| Iron Block | Iron Block | Iron Block |
| Iron Block | Stick | Iron Block |
| - | - | - |

* 6 × Iron Block
* 1 × Stick

Note for vanilla carts: an ordinary minecart in a default world uses the
classic movement system, which limits it to roughly 2.2 blocks/tick (~5x) even
on a high-speed rail. Enable the **Minecart Improvements** data pack and
ordinary carts get the full 20x too. The Golden Minecart always gets it,
because its movement is forced onto the new system (see below).

## Why doesn't it fly off slopes any more?

A default 26.2 world has `minecart_improvements` disabled, so minecarts use the
classic movement code. That code only adjusts a cart's height on a slope when
the cart moves exactly one block in a tick — a 5x cart covers 2 blocks per
tick, skips the adjustment and derails at the top of a slope, which is why a
fast cart could shoot back the other way.

The mod therefore puts its carts on the new "Minecart Improvements" movement
behavior in **every** world (it walks the track rail by rail and is correct at
any speed), and falls back to the vanilla default for the
`max_minecart_speed` game rule when that rule is missing from the world.
Slopes, curves and junctions now behave at 5x and at 20x.

## Building

Requirements: JDK 25, internet access (Gradle downloads Minecraft + Fabric).

```bash
./gradlew build
```

The mod jar lands in `build/libs/crazymotives-1.0.0.jar`. Drop it into your
`.minecraft/mods` folder (requires Fabric Loader >= 0.19.3 and Fabric API
0.156.0+26.2 for Minecraft 26.2).

## Project layout

```
src/main/java/com/crazymotives/       # entity, item, registries (common)
src/main/java/com/crazymotives/block/ # high-speed rail block + registration
src/main/java/com/crazymotives/mixin/ # minecart movement + rail behaviour fixes
src/client/java/com/crazymotives/   # client renderer (golden texture)
src/main/resources/                   # fabric.mod.json, models, recipe, lang
```
