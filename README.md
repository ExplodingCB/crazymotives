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

## Building

Requirements: JDK 25, internet access (Gradle downloads Minecraft + Fabric).

```bash
./gradlew build
```

The mod jar lands in `build/libs/golden-minecart-1.0.0.jar`. Drop it into your
`.minecraft/mods` folder (requires Fabric Loader >= 0.19.3 and Fabric API
0.156.0+26.2 for Minecraft 26.2).

## Project layout

```
src/main/java/com/goldenminecart/     # entity, item, registries (common)
src/client/java/com/goldenminecart/   # client renderer (golden texture)
src/main/resources/                   # fabric.mod.json, models, recipe, lang
```
