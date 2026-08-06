# Minecart Overhaul — Design & Roadmap

Target: **Minecraft 26.2 / Fabric**. Current mod id: `goldenminecart` (see "Open decisions").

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

### Ballast (user idea)
Blocks under the rail grant speed. Checked at most 2 blocks deep, cached per rail position.
| Under rail | Multiplier |
|---|---|
| 1 layer gravel | 2x |
| 2 layers gravel | 5x |
| (extensible: deepslate/blackstone tiers, "concrete bed") | tbd |

Implementation: `TrackScanner.ballastMultiplier(level, railPos)` — reads `railPos.below()` and
`railPos.below(2)`; result cached in a small per-chunk map invalidated on block update.

### High-Speed Rail (in progress)
3-wide train-track look, `PoweredRailBlock` semantics, 6 iron blocks + stick -> 64, **20x**.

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
1. **Mod identity**: rename `goldenminecart` -> e.g. `railworks` **now** (item/block IDs change; painless
   today, breaks worlds later)?
2. **Multiplier stacking**: confirm "track bonuses take the max, cart tier multiplies" (see §0).
3. **Global speed clamp**: proposed default 8 blocks/tick (160 m/s) — the value the new movement is
   verified stable at; higher needs the chunk-loader tower.
4. **Tier list**: confirm wood/iron/gold/diamond/netherite and their multipliers.
5. Should ballast work under **any** rail, or only under normal rails (so HSR stays the premium option)?
