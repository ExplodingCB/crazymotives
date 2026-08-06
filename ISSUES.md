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

## Subsystem verification status

| Feature | Status | Evidence |
|---|---|---|
| Signal tower chunk loading | **FIXED+VERIFIED** | see #10 |
| Station block (stop / launch / comparator) | **FIXED+VERIFIED** | see #11 |
| Junction routing + destination tags | **FIXED+VERIFIED** (server side) | see #12 |
| Ballast 2×/5× | **MEASURED — 1 layer is a no-op** | see #13 |
| Brake / booster rails | **CUT** (removed on user request) | see #14 |
| Unpowered high-speed rail braking, from-rest push | Medium | Reasoned, not measured |
| Player-interaction handlers (tag a cart, bind a junction) | OPEN | Needs a client; server-side routing they feed is verified |
| All client visuals (models, textures, item icons, Mod Menu entry) | Medium | No client has ever been run |

### 10. Signal tower leaked chunk tickets — **FIXED+VERIFIED**
`SignalTowerBlockEntity` called `ServerLevel#setChunkForced`, which is **not a ticket** — it is the world-global
`/forceload` set, persisted in `level.dat`. Measured on a live server:
- placing a tower made 25 chunks appear in `/forceload query`;
- breaking the tower ran `setChunkForced(false)` over that whole square and **deleted the player's own
  force-loaded chunks** along with its own (no ownership, no refcount);
- because the flag is persisted, a crash / `kill -9` / a BE removed while its chunk was unloaded left those chunks
  force-loaded **forever, with no tower** — the permanent leak.

Fix (`SignalTowerTickets`): a real `TicketType` built as
`new TicketType(NO_TIMEOUT, FLAG_LOADING | FLAG_SIMULATION | FLAG_KEEP_DIMENSION_ACTIVE)` — deliberately **without**
`FLAG_PERSIST`, so nothing is ever written to disk and a crash self-heals on restart. 26.2 API:
`ServerChunkCache#addTicketWithRadius(TicketType, ChunkPos, radius)` / `removeTicketWithRadius(...)`; radius 2
means ticket level `33 - 2 = 31` = `ENTITY_TICKING_LEVEL`, so the chunks really **tick**, not merely load.
`TicketStorage#addTicket` de-duplicates by (type, level), so the mod keeps its own **per-chunk reference count**;
plus an `audit()` sweep every 100 ticks that releases any position that is no longer a running tower.
The tower now runs **only while redstone powered** (`powered` blockstate) — an always-on chunk loader you can place
by accident is a server hazard, and "off means off" is a testable release path.

Verified on a dedicated server, no player, `/forceload query` **empty** the whole time:
- powered tower ⇒ a minecart 30 blocks away in chunk (314,314) falls `250 → 228 → 198 → 166`;
- cut power ⇒ released within 3 s, `data get block` at 5030 = "That position is not loaded";
- break the block ⇒ same, released in the same tick (log line);
- **two overlapping towers, break one** ⇒ the shared chunk still ticks (cart falls 250→228→198→166) while the
  broken tower's exclusive chunk freezes a cart at exactly `y=250.0` — the refcount holds;
- server stop ⇒ `Signal towers released 25 chunk tickets ... on shutdown`; after restart `/forceload query` is
  empty and nothing is loaded.

Known limitation (documented, not a bug): after a restart a tower stays dormant until its chunk ticks again
(a player comes near, or a neighbouring tower covers it). A loader that resurrects itself out of an unloaded chunk
cannot be made leak-proof, so this mod does not try.

### 11. Station let fast carts tunnel straight through — **FIXED+VERIFIED**
`StationBlockEntity` only scanned **every 4th tick** and used a point-in-box test on `cart.blockPosition()`.
Measured: a cart doing **1.16 blocks/tick** sailed straight past the station (5013.9 → 5026.7 in consecutive
samples) and was never caught. Our own carts run at 4–8 b/t, so the station was unusable for the mod's own carts.
Fix: scan **every tick** and use a **swept** test — the cart's bounding box expanded backwards along its
delta-movement, tested against the 5 catch cells; a cart that tunnelled past is snapped back onto the platform.
Verified: cart arriving at 1.16 b/t is parked at `x=5019.90`, `Motion [0,0,0]`, `Holding: 1b`; comparator
`OutputSignal: 15` and the lamp lights; power the station (`facing=east`) ⇒ cart launched east
5020.5 → 5027.0 → 5030.1 and comparator drops back to `0`.
Gotcha for builders: a comparator placed against the station **feeds back into it**, which powers the station and
turns "hold" into "launch". Read the comparator through a repeater or from a non-adjacent block.

### 12. Junction rail switched but never sprang back — **FIXED+VERIFIED**
Both routing paths work, but the switch stayed bent. Measured before the fix: a powered junction with exit=north
threw the cart onto the branch correctly, and then the **next** cart on the main line was derailed onto the branch
too, because the shape was left at `north_south`.
Fix: `JunctionRailBlockEntity` now remembers the shape the junction had **when the routed cart arrived**
(`IdleShape`), and a scheduled tick 4 ticks later springs the switch back once the block is clear (and re-arms
if a cart is still on it). A cart that is not routed also restores the idle shape.
Verified on a live server (junction BE configured headless with `/data merge block`, cart destination injected with
`/summon ... {"fabric:attachments":{"crazymotives:destination":"BRANCH"}}`):
- untagged cart, junction unpowered ⇒ passes straight through (5017 → 5023 → 5030), plain-rail behaviour;
- `RedstoneExit:"north"` + powered ⇒ cart leaves the main line and takes the branch (z 5010.5 → 5007.6 → 5004.4);
- **after** that route, the next unpowered cart goes straight through again — the derail is gone;
- `Routes:{BRANCH:"north"}` on an **unpowered** junction routes a cart tagged `BRANCH` onto the branch;
- control: a cart tagged `OTHER` (no binding) passes straight through.
Still unverified: the two player-interaction handlers (right-click a cart with a named Destination Tag;
right-click a junction to bind/unbind/cycle). They only produce the `destination` string and the BE fields that the
verified code above consumes, but they need a client to exercise.

### 13. Ballast measured — one layer is a no-op — **OPEN (balance)**
100-block powered-rail test lines, identical except for the bed, vanilla minecart, terminal speed in blocks/tick:

| Bed under the rail | Terminal speed | vs. stone |
|---|---|---|
| stone (control) | **1.50** (asymptotic) | 1.00× |
| 1 layer gravel (`ballastOneLayerMultiplier = 2.0`) | **1.44** | 1.00× — no measurable gain |
| 2 layers gravel (`ballastTwoLayersMultiplier = 5.0`) | **3.90** (hard, sustained) | 2.6× |

Why: ballast raises the *speed cap*, and the base cap works out at ≈0.78 b/t (3.90 / 5). One layer therefore caps
at ≈1.56 b/t, which is exactly where a powered rail's drag equilibrium already puts the cart (1.50), so the 2×
is invisible. Two layers cap at 3.90 and the cart really reaches and holds it.
To make one layer feel like anything, `ballastOneLayerMultiplier` has to go above ~2.5.

### 15. Two small known gaps (documented, not fixed)
- `config.forceNewMovement` was loaded, sanity-checked and logged but **never consulted** — `AbstractMinecartMixin`
  swapped the movement behaviour unconditionally. Now wired. **Caveat:** setting it to `false` puts our fast carts
  back on classic movement, which derails above ~1 block/tick (bug #1). The speed pipeline is *not* clamped down
  when the flag is off, so `forceNewMovement=false` re-introduces the original slope bug by design — it is a
  compatibility escape hatch, not a supported mode.
- The per-cart ballast cache (`Ballast.Cache`) is keyed on rail position only, so breaking the gravel under a
  **stationary** cart keeps the stale multiplier until the cart moves to another block. Harmless;
  `TrackScanner.forget(cart)` / `Ballast.Cache.invalidate()` exist if a block-update hook is ever wanted.

### 14. Brake and booster rails — **CUT** (and they never worked)
Removed on the user's request ("we already have the high-speed rail"). Worth recording *why* removing them cost
nothing: both `BrakeRailBlock` and `BoosterRailBlock` declared
`protected void entityInside(BlockState, Level, BlockPos, Entity)` — a 4-argument signature that **overrides
nothing** in 26.2. The real hook is
`entityInside(BlockState, Level, BlockPos, Entity, InsideBlockEffectApplier, boolean)`.
So neither rail ever touched a minecart; they compiled green and were pure decoration.
**Rule for any future rail/block that reacts to an entity: use the 6-argument `entityInside` and put `@Override`
on it so the compiler catches this.**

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
- **`pause-when-empty-seconds` is why "26.2 doesn't tick without a player" was believed for so long.** The 26.2
  dedicated server's default `pause-when-empty-seconds=60` in `server.properties` **pauses all ticking** 60 s after
  the last player leaves — the log says `Server empty for 60 seconds, pausing`. Set it to `-1` in
  `run/server.properties` (done) and headless measurement works: force-loaded *and* ticketed chunks tick, entities
  fall, redstone runs, carts move. Every movement/physics claim in this file can now be measured without a client.
- Headless observables that work well:
  `/data get block <x> <y> <z>` answers "That position is not loaded" for an unloaded chunk (a free chunk-load
  probe); a summoned minecart that falls proves a chunk is *entity ticking*, not merely loaded; block-entity NBT is
  writable with `/data merge block`, and Fabric data attachments can be injected at spawn with
  `/summon ... {"fabric:attachments":{"<mod>:<key>":...}}` — that is how junction routing was tested with no client.
- `/forceload add` spreads *loading* 2 chunks past the chunks it marks, so a "is this chunk loaded?" probe must be
  at least 3 chunks clear of any other ticket, or you will measure the spread instead of your own ticket.
- `BlockBehaviour#entityInside` in 26.2 is
  `(BlockState, Level, BlockPos, Entity, InsideBlockEffectApplier, boolean)`. Writing the older 4-argument form
  compiles fine, overrides nothing and silently does nothing — this is how the brake and booster rails shipped
  as pure decoration. Always put `@Override` on it.
- Chunk tickets in 26.2: `ServerChunkCache#addTicketWithRadius(TicketType, ChunkPos, r)` /
  `removeTicketWithRadius(...)`; the ticket level is `33 - r` and `31` is `ENTITY_TICKING`. `TicketType` has a
  public constructor, so a mod can make its own; leave `FLAG_PERSIST` off and a crash cannot leak.
  `TicketStorage#addTicket` de-duplicates by (type, level) — overlapping consumers **must** be reference counted
  by the mod, or releasing one drops the chunk for all of them.
- `ServerLevel#setChunkForced` is **not** a ticket: it is the world-global `/forceload` set, persisted in
  `level.dat`, shared with the player's own `/forceload`. Never use it for a mod chunk loader.
- A comparator placed directly against a block it is reading also **powers** that block. Blocks that both emit a
  comparator signal and react to redstone (the station) need the comparator read through a repeater.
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


### 16. Track bonuses and cart tiers were both invisible in play — **FIXED (measured in sim)**
Two user-reported symptoms, one root cause each, found only by playtesting:
- *"double gravel is as fast as the high-speed rail"* — every track bonus clamped to the same per-tier ceiling
  (golden: plain 2.0, 1× gravel 4.0 capped, 2× gravel 4.0 capped, high-speed 4.0 capped → identical).
  Fix: per-track **ceiling fraction** — high-speed 100 %, 2 layers 80 %, 1 layer 65 %, plain multiplier-limited.
- *"upgraded carts perform the same with or without gravel"* — the propulsion ceiling from the physics audit:
  boost is once-per-tick, so terminal speed is `0.06/(1−drag)` = **2.40 b/t for every tier**, regardless of cap.
  Raising a ceiling did nothing because no cart could climb to it.
  Fix: **per-tier rolling drag** (`TierBearingsMixin`, drag = 1 − 0.06/ceiling — "better bearings").

Measured on the audited simulator (blocks/tick), before → after:

| tier | plain | 1× gravel | 2× gravel | high-speed |
|---|---|---|---|---|
| wooden | 0.36 | 0.66 | 0.86 | 1.00 |
| golden | 2.06 | 2.66 | 3.26 | 4.00 |
| diamond | 2.40 → **3.26** | 2.40 → **3.96** | 2.40 → **4.86** | 6.00 |
| netherite | 2.40 → **4.86** | 2.40 → **5.26** | 2.40 → **6.46** | 8.00 |

Monotonic in both directions now. Note a ballast-specific boost proved **unnecessary**: once drag scales with the
tier, terminal speed exceeds every track cap, so the cap alone decides the result — one less mixin.

**Config note:** `ballastOneLayerMultiplier = 2.0` is measurably worthless (the verifier measured 1.44 b/t vs a
1.50 stone control) because one layer's cap lands right on the drag equilibrium. It needs to exceed ~2.5 to be felt.
