# Minecart Overhaul — Design & Roadmap

Target: **Minecraft 26.2 / Fabric**. Current mod id: `crazymotives` (see "Open decisions").

## 0. The one rule that makes everything compose

Every speed feature funnels through **one hook**: `AbstractMinecart.getMaxSpeed(ServerLevel)`.
Both of 26.2's movement systems (classic `OldMinecartBehavior` and `NewMinecartBehavior`) read the
speed cap from that single entity method, so all modifiers are computed in one place:

```
finalSpeed = BASE (0.4 blocks/tick = 8 m/s)
           * cartTier          (iron 1x, gold 5x, diamond 8x, netherite 12x ...)
           * trackMultiplier   ( = max(railType, ballast) — track bonuses do NOT stack with each other )
           , clamped to CONFIG.maxBlocksPerTick
```

Why `max(...)` and not a product: gold (5x) on high-speed rail (20x) on 2-layer ballast (5x) would be
500x = 4000 m/s. The cart would outrun chunk loading and the server would never keep up.
Track bonuses therefore compete (best one wins), cart tier multiplies on top, and a global clamp keeps
it sane.

**This is implemented, in `com.crazymotives.speed`.** The formula lives in exactly one method:

```java
SpeedPipeline.maxSpeedFor(AbstractMinecart cart, ServerLevel level, double vanillaBase)
    = min( vanillaBase * cartTierMultiplier(cart) * TrackScanner.trackMultiplier(cart, level),
           max( min(cart tier ceiling, CONFIG.maxBlocksPerTick), vanillaBase ) )
```
(the trailing `max(..., vanillaBase)` guarantees a badly configured clamp can never make a cart
*slower* than vanilla)

Nothing else in the mod is allowed to multiply a speed. Two callers reach it:

| Caller | Applies to |
|---|---|
| `mixin/AbstractMinecartSpeedMixin` (`@Inject` at `getMaxSpeed` RETURN) | every **vanilla** cart — so track bonuses work for plain minecarts too |
| each cart's own `getMaxSpeed` override (`GoldenMinecart`, `cart/TieredMinecartEntity`) | **tiered** carts |

The mixin **skips any cart implementing `speed.TieredMinecart`**, because those already ran the
pipeline themselves; otherwise the track bonus would be applied twice.

### Extension points (add a tier / a rail without touching the pipeline)
- **New cart tier** — implement `speed.TieredMinecart { double speedMultiplier(); }` and delegate
  `getMaxSpeed(ServerLevel)` to `SpeedPipeline.maxSpeedFor(this, level, super.getMaxSpeed(level))`.
- **New fast rail** — implement `speed.SpeedRail { double railSpeedMultiplier(level, pos, state); }`
  on the block; `TrackScanner.railTypeMultiplier` picks it up automatically. The bonus may depend on
  the block state (e.g. only while powered).
- **New ballast material** — add the block to the `#crazymotives:ballast` block tag. No code.

### Config — `config/crazymotives.json`
Read once in `CrazymotivesMod.onInitialize` by `config.CrazymotivesConfig.load()`, then available
everywhere as `CrazymotivesConfig.get()`. A missing file, a missing key, a wrong type or a corrupt
file all fall back to the defaults (and never crash); values are sanity-clamped (finite, `>= 1.0`,
`maxBlocksPerTick <= 50` = the vanilla game-rule ceiling). The complete file is written back after
loading, so users always get a full template.

| Key | Default | Meaning |
|---|---|---|
| `goldenMinecartMultiplier` | 5.0 | golden cart tier |
| `highSpeedRailMultiplier` | 20.0 | high-speed rail track bonus |
| `ballastOneLayerMultiplier` | 2.0 | 1 layer of ballast under the rail |
| `ballastTwoLayersMultiplier` | 5.0 | 2 layers of ballast |
| `maxBlocksPerTick` | 16.0 | global clamp on the final speed |
| `configVersion` | 2 | migration marker (bumps stale 8.0 clamps to 16.0) |
| `forceNewMovement` | true | force `NewMinecartBehavior` (see below) |

Individual cart tiers may declare a *lower* ceiling via `TieredMinecart.maxBlocksPerTick()`
(`0.0` = "no tier ceiling, use the global one"). `SpeedPipeline.clamp` takes
`min(tierCap, globalCap)`, so the config value is always a hard safety ceiling on top.

### Hard engineering limits (measured / derived from 26.2 source)
| Limit | Value | Consequence |
|---|---|---|
| Classic movement (`OldMinecartBehavior`) | breaks above **1 block/tick** | derails on slopes; must not be used for fast carts |
| New movement (`NewMinecartBehavior`) | verified clean at **8 blocks/tick** in simulation | required for the whole overhaul |
| `max_minecart_speed` game rule | 1..1000 m/s (50 blocks/tick) | our clamp should stay well under |
| Chunk loading | ~2-4 blocks/tick is comfortable for a riding player | above that, track must be pre-loaded -> see "Signal Tower" |

**Decision: the mod forces `NewMinecartBehavior` for all minecarts** (config-toggleable), plus a guard for
`GameRules.MAX_MINECART_SPEED`, which does not exist in worlds without the `minecart_improvements` flag
(`GameRules.get()` throws `IllegalArgumentException` there — verified).

## 1. Track systems

### Ballast (user idea) — **implemented**
Blocks under the rail grant speed. Checked at most 2 blocks deep, cached per cart.
| Under rail | Multiplier | Config key |
|---|---|---|
| 1 layer of `#crazymotives:ballast` | 2x | `ballastOneLayerMultiplier` |
| 2 layers of `#crazymotives:ballast` | 5x | `ballastTwoLayersMultiplier` |

Which blocks count is a **block tag**, `#crazymotives:ballast`
(`data/crazymotives/tags/block/ballast.json`, gravel by default) — so deepslate/blackstone/"concrete
bed" tiers are a datapack edit, not a code change.

Implementation: `speed/TrackScanner.ballastMultiplier(level, railPos)` reads exactly two blocks,
`railPos.below()` and `railPos.below(2)`, and short-circuits after the first if it is not ballast.
Because this runs every tick for every moving cart, the overload
`ballastMultiplier(cart, level, railPos)` memoises the result in a one-entry `speed/Ballast.Cache`
keyed by the rail `BlockPos` (weak-keyed per cart, so a removed cart is collected normally): while a
cart stays on the same rail block the lookup costs **zero** block reads, and it self-invalidates the
moment the cart moves to a different position.

### High-Speed Rail (in progress)
3-wide train-track look, `PoweredRailBlock` semantics, 6 iron blocks + stick -> 64, **20x**
(`highSpeedRailMultiplier`). At the default clamp the 20x is never fully realised: 0.4 * 20 = 8.0 b/t
is exactly `maxBlocksPerTick`, so a *vanilla* cart on a high-speed rail already tops the mod out.

### Verified speed envelope (`tools/minecart_sim.py`)
Two tracks: (a) flat `EW` -> `ASCENDING_EAST` -> flat `EW`, (b) 60 rolling hills
(`AE` up, 3 flat, `AW` down, 3 flat, repeated).

| Cart / track | b/t | Single slope | 60 rolling hills |
|---|---|---|---|
| vanilla | 0.4 | clean (2 iter/tick) | clean |
| vanilla + 1 layer ballast (2x) | 0.8 | clean | clean |
| golden (5x) / 2 layers ballast (5x) | 2.0 | clean (4 iter) | clean |
| diamond (8x) | 3.2 | clean (5 iter) | clean |
| netherite (12x) | 4.8 | clean (6 iter) | clean |
| vanilla on high-speed rail (20x, clamped) | 8.0 | clean (9 iter) | clean |
| global clamp | 16.0 | clean (16 iter) | clean |
| beyond the clamp | 20.0 / 32.0 | clean | clean |

`NewMinecartBehavior` never derailed and **never hit the Infinity/NaN division path** at any of these
speeds; it simply walks one extra track segment per extra block of travel (`maxIter ~= speed`). The
clamp is therefore a *gameplay and chunk-loading* decision, not a physics limit: at 16 b/t a cart
crosses a chunk every tick and will outrun chunk loading long before the movement code misbehaves.

### Later infrastructure
- **Station block** — stops/holds a train, redstone I/O, auto-dispatch.
- **Switch rail** — redstone or *destination-tag* routing (carts carry a destination tag; junction reads it).
- **Signal block** — track sections that prevent trains rear-ending each other.
- **Signal Tower / rail chunk-loader** — keeps a corridor of chunks loaded ahead of a moving train.
  This is what actually makes 8 blocks/tick usable in survival.
- **Brake rail**, boost pad, banked-curve decoration.

## 2. Cart tiers ("rarities")

| Tier | Speed | Extra |
|---|---|---|
| Wooden | 0.75x | cheap, damaged by heavy loads |
| Iron (vanilla) | 1x | baseline |
| **Golden** (done) | 5x | current mod cart |
| Diamond | 8x | mob/explosion resistant |
| Netherite | 12x | lava immune, keeps momentum off-rails |

Tier is a property of the entity type (one class, tier passed in the constructor) so all tiers share
one entity implementation and one renderer with a per-tier texture.

## 3. Chaining / trains (user idea)

**Data**: each cart stores `coupledTo` (UUID of the cart in front) in synched entity data.
**Coupling**: a `Coupler` item (iron + chain) — right-click cart A then cart B; shift-right-click to uncouple.

**Physics** (runs before `moveAlongTrack`):
```
for each follower:
    targetSpeed   = leader.speed
    gap           = distanceAlongTrack(leader, follower)
    correction    = k * (gap - REST_LENGTH)        // spring
    follower.vel  = railDirection * clamp(targetSpeed + correction, ±maxSpeed)
```
Because carts on rails only have one degree of freedom, a 1-D spring along the rail is stable and cheap.
Coupled carts also ignore vanilla's mutual push logic (otherwise they fight the spring).

**Making furnace/chest carts useful (user idea)**
- **Furnace cart = locomotive**: provides tractive force to the whole train.
  `trainSpeedCap = base * (furnacePower / totalMass)` — each loaded cart adds mass, each fuelled furnace
  cart adds power, so long cargo trains need multiple engines. Fuel burns while pulling.
- **Chest cart = wagon**: hoppers/droppers at a Station block load/unload the entire train;
  a train manifest shows total cargo.
- **Passenger cart**: multi-seat variant so friends ride one train.

## 4. Config
`config/railworks.json`: every multiplier, the global clamp, force-new-movement toggle, coupling rest
length, furnace power/mass constants.

## 5. Roadmap
- **Phase 0 (in flight)** High-Speed Rail block + force-new-movement fix (subagent `high-speed-rail-builder`).
- **Phase 1** Unified speed pipeline + config + **ballast**.
- **Phase 2** Cart tiers (wood/diamond/netherite) + tier textures/recipes.
- **Phase 3** Coupling + furnace propulsion + chest-train logistics.
- **Phase 4** Station, switch (destination routing), signal, chunk-loader tower.
- **Phase 5** Polish: sounds, particles, advancements, in-game guide book.

## 6. Open decisions (need user input)
1. **Mod identity**: rename `crazymotives` -> e.g. `railworks` **now** (item/block IDs change; painless
   today, breaks worlds later)?
2. **Multiplier stacking**: confirm "track bonuses take the max, cart tier multiplies" (see §0).
3. **Global speed clamp**: proposed default 8 blocks/tick (160 m/s) — the value the new movement is
   verified stable at; higher needs the chunk-loader tower.
4. **Tier list**: confirm wood/iron/gold/diamond/netherite and their multipliers.
5. Should ballast work under **any** rail, or only under normal rails (so HSR stays the premium option)?
