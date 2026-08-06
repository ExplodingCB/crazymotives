<!-- ============================================================
     PUT YOUR IMAGE HERE.
     Modrinth: upload it under the Gallery tab first, then click the
     image and copy its direct URL (it looks like
     https://cdn.modrinth.com/data/XXXXXXXX/images/xxxxxxxx.png).
     Paste that URL between the ( ) below and delete this comment.
     ============================================================ -->

<p align="center">
  <img src="PASTE_YOUR_IMAGE_URL_HERE" alt="Crazymotives" width="800">
</p>

<p align="center">
  <em>Minecarts were never the problem. The rails were.</em>
</p>

---

Vanilla minecarts have run at the same **8 blocks per second** since 2011, on the same rails, forever.
**Crazymotives** turns them into an actual transport network: four tiers of cart, five kinds of track,
junctions that route by destination, and stations that can genuinely stop a cart moving at
**160 blocks per second**.

Everything is progression-gated. Your first rail costs no ore at all. Your last one costs a Nether Star.

## The one rule worth knowing

> **A better cart raises how fast you *can* go. Better track decides how much of that you actually *get*.**

Cart tier sets a ceiling. Track type decides what fraction of it you reach. Neither alone is enough —
a Netherite Minecart on plank rails is a waste of a Nether Star, and a High-Speed Rail under a wooden
cart is a waste of iron.

## Carts

| Cart | Recipe | Top speed |
|---|---|---|
| **Wooden Minecart** | 5 logs — `L L` / `LLL` | 1.0 b/t |
| **Golden Minecart** | 6 gold + 1 diamond — `GDG` / `GGG` | 4.0 b/t |
| **Diamond Minecart** | 4 diamonds + **Heavy Core** — `D D` / `DHD` | 6.0 b/t |
| **Netherite Minecart** | 4 netherite ingots + **Nether Star** — `N N` / `NSN` | 8.0 b/t |

*(A vanilla minecart does 0.4 b/t. Netherite is 20× that.)*

## Track

| Track | Recipe | Yield | What it does |
|---|---|---|---|
| **Wooden Rail** | 6 planks + stick | 16 | No ore whatsoever. Caps carts at 60%. |
| **Copper Powered Rail** | 6 copper + stick + redstone | 6 | A real powered rail, 80% cap. Copper is everywhere. |
| **Gravel ballast** | gravel *under* any rail | — | 1 layer 65%, 2 layers 80%. Free speed from a shovel. |
| **High-Speed Rail** | 6 iron **blocks** + stick | 64 | The full ceiling, and it glows when powered. |
| **Junction Rail** | 6 iron + comparator | 6 | Routes carts by destination or redstone. |

Measured on a live server, netherite cart, all track powered:

```
high-speed rail       8.34 b/t   ####################
gold powered rail     4.86 b/t   ############
copper powered rail   3.90 b/t   #########
wooden rail (wooden cart)  0.11 b/t vs 0.19 on plain rail
```

## Junctions and destinations

Craft a **Destination Tag**, name it on an anvil, right-click a cart to tag it, then right-click a
**Junction Rail** to bind that destination to a direction. Tagged carts now steer themselves through
your network. Junctions are three blocks wide, curve properly, and spring back to neutral so the cart
behind doesn't derail.

Prefer redstone? Power the junction instead. It works either way.

## Stations

A **Station** catches a cart, parks it, and holds it. Power it and it launches the cart in the
direction it faces. It reports "cart waiting" to a comparator, so your redstone can react.

This exists for a real reason: vanilla's stopping logic runs once per tick, so braking distance grows
*quadratically* with speed — vanilla rails simply cannot catch a cart doing 8 b/t. The Station can.

## The manual is in the game

You are handed the **Crazymotives Rail Manual** the first time you join. 29 pages, real book UI, every
recipe and every number, including the non-obvious traps. Lost it? One book plus any minecart.

## Requirements

- **Minecraft 26.2** · **Fabric Loader 0.19.3+** · **[Fabric API](https://modrinth.com/mod/fabric-api)**
- [Mod Menu](https://modrinth.com/mod/modmenu) optional — adds an in-game config screen

Every speed above is configurable in `config/crazymotives.json`.

---

<p align="center"><sub>Made with Fabric for Minecraft 26.2</sub></p>
