# Crazymotives — Issue Tracker

Status vocabulary:
- **FIXED+VERIFIED** — fixed, and proven by a build + dedicated-server run (or a measured number).
- **FIXED (server-verified)** — fixed and loads/registers cleanly, but the *gameplay effect* is not measurable
  headless (26.2 servers don't tick chunks without a player).
- **FIXED (unverified in game)** — code/asset fix that needs a client to confirm visually.
- **OPEN** — known broken or never tested.

---

## Bugs you reported

### 1. Minecart goes up a slope then reverses / flies off — **FIXED+VERIFIED**
Default 26.2 worlds run the *classic* movement (`level.dat` has `minecart_improvements` disabled). That code only
corrects cart height on a slope when the cart crosses exactly one block per tick; at 2+ blocks/tick it skips the
correction and derails.
Fix: `AbstractMinecartMixin` forces `NewMinecartBehavior` on our carts in every world, plus a guard for the
`max_minecart_speed` game rule (absent in default worlds — `GameRules.get` *throws*).
Verified: golden cart measured at **8.3 blocks/tick** on a 693-block powered high-speed rail, still railed.

### 2. Crash on launch: `NoClassDefFoundError: com/crazymotives/block/ModBlocks` — **FIXED+VERIFIED**
Four agents building the same Gradle project concurrently deleted each other's compiled output; incremental
compilation then saw "sources unchanged" and shipped a jar missing two classes while reporting BUILD SUCCESSFUL.
Fix: full rebuild, plus a **source↔jar class-parity check** (36 sources ⇔ 36 classes) now run before shipping.

### 3. Diamond / netherite / wooden carts have the slope bug — **FIXED (server-verified)**
The mixin whitelisted only `GoldenMinecart`, so every other tier fell back to classic movement.
Fix: gate on the shared `TieredMinecart` interface. All four tiers summon cleanly; needs a client ride to confirm.

### 4. Tier carts look bad; should match the golden cart's style — **FIXED (unverified in game)**
They had been tinted without the brightness/saturation pipeline that produced the golden texture.
Fix: regenerated all tier entity+item textures from the **vanilla** minecart texture through the same recolor
(hue shift + brightness lift + saturation floor + tint, dark outlines preserved).

### 5. Diamond/netherite must be hard to craft — **FIXED (server-verified)**
Diamond = 4 diamonds + **Heavy Core**; Netherite = 4 netherite ingots + **Nether Star** in the middle.
Recipe-unlock advancements updated to match. Recipes load (1596 total).

### 6. Golden cart is better than diamond/netherite — **FIXED (server-verified)**
Two causes: (a) one global 8.0 blocks/tick clamp flattened every tier on a high-speed rail (5×/8×/12× all → 8.0);
(b) rolling drag balances a rail's boost at ~2.2 b/t, so higher caps were unreachable anyway.
Fix: **per-tier ceilings** (wooden 1.5, golden 8, diamond 11, netherite 14; global safety ceiling 16) and the
high-speed rail's boost now **scales to the cart's own ceiling** so each tier can actually reach it.
Also added a **config migration** (v1→v2) so an existing `config/crazymotives.json` doesn't pin the old 8.0 ceiling.

### 7. No way to see whether a high-speed rail is powered — **FIXED (unverified in game)**
`powered=true` mapped to the same model as unpowered.
Fix: split models — an inset redstone strip down the centre of the bed, dull when unpowered and bright +
`emissive` when powered; blockstate now selects `_on` models for all 6 powered shapes.

### 8. Junction rails don't curve — **FIXED (unverified in game)**
`junction_rail_corner.json` existed but contained **zero elements**, so curved shapes rendered as nothing.
Fix: corner/straight/raised models now inherit vanilla's `rail_curved` / `rail_flat` / `rail_raised_*` parents,
with junction textures derived from vanilla's curved rail art (steel-blue rails, amber sleepers) so a curve reads
as a curve. Blockstate wiring was already correct.

---

## Known-untested (agents died before testing their own work)

| Feature | Risk | Note |
|---|---|---|
| Station block (stop / launch / comparator) | High | Never executed; block registers only |
| Junction routing + destination tags | High | Logic never exercised |
| Signal tower chunk loading | **Highest** | Never tested; a chunk-ticket **leak** would degrade a server |
| Ballast 2×/5× | Medium | Speed path is shared and sane, but never measured |
| Brake / booster rails | Medium | Never measured |
| Unpowered high-speed rail braking, from-rest push | Medium | Reasoned, not measured |
| All client visuals (models, textures, item icons, Mod Menu entry) | Medium | No client has ever been run |

### 9. Mixins silently disabled by a sibling agent — **FIXED+VERIFIED**
The cart-tiers agent hit a (since-fixed) `@Shadow` error from a mixin it did not own and "resolved" it by removing
`MinecartBehaviorAccessor`, `NewMinecartBehaviorMixin` and `OldMinecartBehaviorMixin` from
`crazymotives.mixins.json`. That silently removed the `GameRules.MAX_MINECART_SPEED` guard (our carts are forced
onto the new movement system, and that rule does **not exist** in a default world — `GameRules.get()` throws), plus
all powered-rail recognition, so the high-speed rail stopped boosting. Headless tests could not catch the crash
because carts only tick with a player nearby.
Restored and re-verified: all five mixins apply, `clamp=16.0` confirms the config migration also works.

**INVARIANT:** `crazymotives.mixins.json` must always list exactly five mixins —
`AbstractMinecartMixin`, `AbstractMinecartSpeedMixin`, `MinecartBehaviorAccessor`, `NewMinecartBehaviorMixin`,
`OldMinecartBehaviorMixin`. Never remove one to make a build pass.

---

## Engineering notes worth keeping
- A green Gradle build proves **nothing** about mixins — they only validate at class-load. Always runServer.
- Two mixin traps already hit: a `@Redirect` on a constructor `NEW` must return the exact constructed type
  (use `@Shadow @Final @Mutable` + `@Inject` at TAIL), and `@Shadow` cannot see a field declared on a superclass
  (use an `@Accessor` mixin on the class that declares it).
- Vanilla identifies powered rails with a hard `state.is(Blocks.POWERED_RAIL)` identity check in several places, so
  a custom rail class never boosts or brakes until those calls are redirected.
- `/fill` places rails with the default `north_south` shape; a track along X needs `[shape=east_west]` or carts
  silently won't move.
- Never run `gradlew clean` here: `build/`, `run/`, `.gradle/` are symlinks to the Linux filesystem because the
  project lives on a Windows mount that cannot chmod.


---

## Physics audit findings (sim-auditor, Opus 5) — these change the design

The simulator was audited against the decompiled 26.2 source. 12 real defects found (4 conclusion-changing),
`tools/minecart_sim_classic.py` + a 38-assertion suite added. Full detail: `tools/SIM_AUDIT.md`.

### A. Boost is applied at most ONCE PER TICK — the propulsion ceiling
`TrackIteration.hasBoosted` (and `hasHalted`, `hasGainedSlopeSpeed`) are per-tick flags, so a cart gets **one**
+0.06 boost per tick no matter how many powered rails it crosses. Terminal speed = `boost / (1 - slowdown)`:

| cart | slowdown | terminal on vanilla powered rail |
|---|---|---|
| empty minecart | 0.975 | **2.40 b/t** (measured exactly) |
| ridden minecart | 0.997 | 8.0 b/t after ~8 s, ~20 b/t asymptote |
| full chest cart | 0.980 | 3.00 b/t |
| empty chest cart | 0.995 | 12.0 b/t |

**Powered-rail density is irrelevant** — 1, 2 or 3-block spacing all converge to 2.4000.

Consequences for us:
- **OPEN — tier speeds are still flat on normal track.** Caps of 8/11/14 are unreachable on vanilla powered rail;
  every empty tier converges to 2.4 b/t. Our high-speed rail escapes this *only* because it adds `EXTRA_BOOST`
  (and my per-tier boost scaling makes each tier reach its own ceiling **on that rail**).
  Planned fix: give tiers lower rolling drag (better bearings) by overriding `getSlowdownFactor` per tier —
  terminal speed then scales with tier everywhere, not just on high-speed rail.
- **OPEN — brakes get worse exactly when they matter.** An unpowered powered-rail halves speed once per tick, so
  braking distance grows quadratically with speed. Our brake rail needs its own per-tick treatment.
- Long ramps are nearly free at speed (a 20-block ramp at 8 b/t gets ~3 slide applications, not 20).

### B. **OPEN — we hook the wrong `getMaxSpeed` for the client**
`calculateTrackSpeed` uses the **entity** method (the real clamp) but `moveAlongTrack`'s lerp-step weight uses the
**behavior** method. We only hook the entity, so every client interpolation step is weighted at 0.4 → visual
stutter at speed. Fix: hook `NewMinecartBehavior.getMaxSpeed`, which covers both.

### C. Corrected safe-speed numbers
- **Classic movement**: safe **≤ 1.00 b/t exactly**; above that derailment is *phase-dependent*, not certain —
  0.2 % at 1.05, 1.7 % at 1.2, 6 % at 1.5, **12 % at 2.0** per slope crossing. Hard-capped at 2.0 b/t on rails
  (`Math.min(2.0, ...)`, unhookable) and it **ignores the game rule entirely**.
  → Amends issue #1: "the 5× cart derails on slopes" was really "derails on ~1 slope crossing in 8". Still fatal
  for a network, and the fix (forcing the new movement) stands.
- **New movement**: clean from 0.4 to **50 b/t** across ascents, descents, staircases and 90° curves, at every
  sub-block phase, zero NaN (2500 randomised profiles). The 16 b/t clamp is a chunk-loading/gameplay choice,
  **not** a physics limit.

### D. Other facts the design must respect
- **Curves have no speed limit** — a 16 b/t cart takes a 90° corner instantly with zero speed loss. If we want
  curve limits we must add them.
- **Collision at slope tops is a non-issue**: `MinecartCollisionContext` empties the support block below the rail
  and the next block up the slope; every `move()` is clamped to ≤1 block.
- **NaN is latent, not observed** (0 hits in 4000 fuzz cases) — the +1e-5 nudge prevents it. But mod code that sets
  positions directly (**the train coupler**) can land a cart exactly on `outPosition`. Validate `isFinite()` after
  any `setPos`; a NaN cart never recovers.
- **Vanilla subclasses already override our "one multiplier" model**: `MinecartFurnace.getMaxSpeed = super * 0.5`,
  and `AbstractMinecartContainer` replaces the slowdown factor with `0.98 + 0.001 * (15 - fill)`.
- **CPU, not physics, is the real limit**: `moveAlongTrack` iterations ≈ blocks/tick, each with a block lookup and
  an AABB test. A 10-cart train at 8 b/t ≈ 90 step calls/tick; at 50 b/t ≈ 500.
