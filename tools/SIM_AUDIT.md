# SIM_AUDIT.md — independent audit of `tools/minecart_sim.py` (Minecraft 26.2)

**Auditor:** independent re-derivation from the 26.2 client jar.
**Method:** every constant, switch-case index, table entry and control-flow branch below
was re-read from the decompiled source and, where the decompiler emits a synthetic
`$SwitchMap` reference, from `javap -c` bytecode. Nothing here is inferred.

**Artifacts inspected**

| Artifact | How |
|---|---|
| `NewMinecartBehavior`, `OldMinecartBehavior`, `MinecartBehavior`, `AbstractMinecart`, `Minecart` | CFR 0.152 decompile at `/tmp/mcdec/net/minecraft/world/entity/vehicle/minecart/` |
| `NewMinecartBehavior$1`, `OldMinecartBehavior$1` (the `$SwitchMap$…$RailShape` tables) | `~/jdk25/bin/javap -p -c` on the extracted `.class` files |
| `Vec3`, `Mth`, `Entity.applyGravity`, `GameRules`, `RailShape`, `BaseRailBlock`, `MinecartCollisionContext`, `AbstractMinecartContainer`, `MinecartFurnace` | CFR / javap |

**Deliverables**

| File | Status |
|---|---|
| `tools/minecart_sim.py` | corrected `NewMinecartBehavior` port (public API preserved, additions listed below) |
| `tools/minecart_sim_classic.py` | **new** — faithful `OldMinecartBehavior` port, so C2 is *simulated*, not merely *read* |
| `tools/test_minecart_sim.py` | **new** — 38 assertions, plain `python3`, all passing |
| `tools/SIM_AUDIT.md` | this file |

---

## 0. What the weak spots turned out to be

### 0.1 The inferred `$SwitchMap` mapping — **CORRECT** (lucky, but correct)

`javap -p -c NewMinecartBehavior$1.class`:

```
12: getstatic  RailShape.ASCENDING_EAST     18: iconst_1   19: iastore
27: getstatic  RailShape.ASCENDING_WEST     33: iconst_2   34: iastore
42: getstatic  RailShape.ASCENDING_NORTH    48: iconst_3   49: iastore
57: getstatic  RailShape.ASCENDING_SOUTH    63: iconst_4   64: iastore
```

`OldMinecartBehavior$1` is byte-for-byte the same mapping. Both `calculateSlopeSpeed`
and `isDecending` share this one table (there is only one `$SwitchMap` array per
synthetic class). **`case1=AE, case2=AW, case3=AN, case4=AS` confirmed.**
The sim now asserts this (`t02`) and additionally cross-checks the *sign convention*
against `EXITS` (`t03`: the slide always points at the exit whose `y == -1`).

### 0.2 `AbstractMinecart.EXITS` — **CORRECT**, and the sim was missing the four curves

Verified verbatim: `NS(zNeg,zPos) EW(xNeg,xPos) AE(xNegBelow,xPos) AW(xNeg,xPosBelow)
AN(zNeg,zPosBelow) AS(zNegBelow,zPos) SE(zPos,xPos) SW(zPos,xNeg) NW(zNeg,xNeg)
NE(zNeg,xPos)`. The old sim only defined the six straight/slope shapes, so **curves
could not be simulated at all** — the largest single coverage gap.

### 0.3 Which `getMaxSpeed` is called where — **settled**

```
AbstractMinecart.getMaxSpeed(ServerLevel)            -> return this.behavior.getMaxSpeed(level);   // pure delegation
NewMinecartBehavior.getMaxSpeed(ServerLevel)         -> gamerule maxMinecartSpeed * (inWater?0.5:1) / 20.0
OldMinecartBehavior.getMaxSpeed(ServerLevel)         -> inWater ? 0.2 : 0.4        (HARDCODED, ignores the gamerule)
MinecartFurnace.getMaxSpeed(ServerLevel)             -> super * (inWater ? 0.75 : 0.5)
```

| Call site | Receiver | Physical effect |
|---|---|---|
| `NewMinecartBehavior.calculateTrackSpeed` — `Math.min(len, this.minecart.getMaxSpeed(level))` | **ENTITY** | **the real speed clamp** |
| `NewMinecartBehavior.moveAlongTrack` — `Math.min(stepLength, this.getMaxSpeed(level))` | **BEHAVIOR** | lerp-step *weight* only → **client interpolation, cosmetic** |
| `AbstractMinecart.comeOffTrack` — `this.getMaxSpeed(level)` | **ENTITY** | clamp on x/z once off-rail |
| `OldMinecartBehavior.moveAlongTrack` — `this.minecart.getMaxSpeed(level)` | **ENTITY** | clamp on the per-tick `move()` |

**Conclusion for the mod:** a mixin on `AbstractMinecart.getMaxSpeed` **does** take effect
on the physics in both behaviours. But because the lerp weight goes through the *behavior*
method, hooking only the entity leaves every interpolation step weighted at the vanilla
0.4 cap; at high speed all steps get the same weight and the client-side visual
interpolation becomes uniform instead of arc-length proportional (visible stutter).
**Recommendation: hook `NewMinecartBehavior.getMaxSpeed` (or both).** Hooking only the
behavior method is sufficient for everything, because the entity method delegates to it.

Also note `MinecartFurnace` halves the max speed and `AbstractMinecartContainer`
replaces the slowdown factor entirely (`0.98 + 0.001*(15 − comparator fill)`), so a full
chest cart keeps 0.980/tick instead of 0.975 — the mod's speed tiers need to account for
per-subclass overrides.

### 0.4 Gamerule ceiling — the mod may not need a mixin at all

`GameRules.MAX_MINECART_SPEED = registerInteger("max_minecart_speed", MISC, default 8, min 1, max 1000, FeatureFlags.MINECART_IMPROVEMENTS)`.
So **vanilla already permits 0.05 … 50.0 blocks/tick** through `/gamerule maxMinecartSpeed`,
gated behind the same experimental flag that enables `NewMinecartBehavior`.

---

## 1. Discrepancy table

Severity key — **A** = changes conclusions · **B** = changes numbers · **C** = cosmetic/coverage.

| # | Location in old sim | What the sim did | What vanilla 26.2 does | Sev | Fixed |
|---|---|---|---|---|---|
| 1 | `Minecart.tick`, `while … guard < 10` | Hard-capped `moveAlongTrack` at **10 iterations**, silently discarding the rest of the tick's movement | `TrackIteration.shouldIterate()` has **no cap**; the loop runs until `movementLeft <= 1e-5`. A 50 b/t cart needs ~49 iterations | **A** | ✅ cap removed; a 10 000-iteration tripwire raises instead of silently truncating. `max_iterations` is now reported |
| 2 | `V3.normalize()` | `if d < 1e-4: return ZERO` | `Vec3.normalize()` uses `1.0E-5f` | **B** | ✅ `1e-5` |
| 3 | `exits()` | Only `NS/EW/AE/AW/AN/AS` — `KeyError` on any curve | 10 shapes incl. `SE/SW/NW/NE` | **A** (no curve coverage at all) | ✅ all 10 |
| 4 | `get_redstone_direction` | Matched `shape in (EW, AE, AW)` / `(NS, AN, AS)` | `AbstractMinecart.getRedstoneDirection` tests `shape == RailShape.EAST_WEST` / `NORTH_SOUTH` **exactly**; slopes and curves return `Vec3.ZERO` | **B** | ✅ exact match; regression test `t20` |
| 5 | `SQRT2 = math.sqrt(2.0)` | double `1.4142135623730951` | `Mth.SQRT_OF_TWO` is a **float**, widened to `1.4142135381698608` | **B** (≈1.7e-8 relative per hill step) | ✅ float constant |
| 6 | `step_along_track` | `if towards_out.horizontal_length() == 0.0: return movement_left` — deliberate deviation | `movement = towardsOut.scale(movement.length() / towardsOut.horizontalDistance())` → `x/0.0` = `Infinity`/`NaN`, which propagates into the entity position **permanently** | **A** (hides a real vanilla NaN bug) | ✅ Java division semantics reproduced (`_jdiv`/`_jmul`); `nan_path_hits` counter + `is_finite()` guard. See §3 |
| 7 | `calculate_track_speed` | No `calculatePlayerInputSpeed` stage | Vanilla runs it **between** slope and halt, and it sets `hasHalted = true` when it fires | **B** for ridden carts with input | ✅ stage present as a documented no-op hook; ordering now matches |
| 8 | `Minecart.tick` | `come_off_track()` never applied the `onGround → scale(0.5)` branch and always applied air drag | `comeOffTrack`: clamp, `if (onGround) scale(0.5)`, `move`, `if (!onGround) scale(0.95)` | **B** off-rail only | ✅ modelled with an `on_ground` flag |
| 9 | `World.state` | `int(pos.x)` — truncates toward zero, so `int(-0.5) == 0` | `Mth.floor` | **B** for any track at negative coordinates | ✅ `math.floor` |
| 10 | `Minecart.tick` | Ran the on-rails/off-rails switch **outside** the loop and wrapped the whole loop in `if on_rails:` | Vanilla always enters the loop; the rails check, `adjustToRails`, and `comeOffTrack` all live **inside** it | **C** (equivalent for tick 1, diverges if the cart leaves the rails mid-tick — which is exactly the derail case) | ✅ structure now mirrors `moveAlongTrack` |
| 11 | `step_along_track` | `new_block` computed from `self.pos` after `move()` | Vanilla reads `BlockPos.containing(newPosition)` — the *pre-collision* target | **C** (identical without collision, differs with it) | ✅ uses `newPosition` |
| 12 | `adjust_to_rails` | No `instant` handling, no `lerpSteps`, no rotation/flip | Vanilla also does rotation/flip bookkeeping | **C** — `setRotation` has no effect on translation in `NewMinecartBehavior` | documented, not modelled |
| 13 | `World` | No solid blocks; no collision at all | `Entity.move` collides using `MinecartCollisionContext` | **C→B** at slope tops (assessed in §4) | ✅ optional approximate AABB sweep + the exact vanilla ignore set |
| 14 | `Minecart` | Single `max_speed` value | entity vs behavior methods are distinct hook points | **C** for vanilla, **A** for reasoning about the mixin | ✅ `max_speed` (entity) and `behavior_max_speed` split |
| 15 | `apply_gravity` | Unconditional `-0.04` | `Entity.applyGravity` skips when gravity == 0; `AbstractMinecart.getDefaultGravity()` = `isInWater() ? 0.005 : 0.04` | **B** in water | ✅ |
| 16 | `apply_natural_slowdown` | No water factor | `newMovement.scale(0.95f)` when `isInWater()` | **B** in water | ✅ |
| 17 | `calculate_slope_speed` | No water factor | `slideSpeed *= 0.2` when `isInWater()` | **B** in water | ✅ |
| 18 | header docstring | "OLD behavior … the 5x golden cart (2.0/tick) derails on slopes" stated as fact | It derails **only for some sub-block phases** (≈12 % of random valid profiles at 2.0 b/t) | **B** (over-claim) | ✅ measured, see §5 |
| 19 | `build_track()` | Cart spawned at `V3(0.5, 70.5, 0)` — `z = 0`, not the rail centre `0.5` | The behaviour snaps z on the first tick, but the demo mixed conventions | **C** | ✅ `z = 0.5` |

### Things the old sim got **right** (re-verified, no change needed)

* `EXITS` for the six shapes it did define.
* `applyNaturalSlowdown` zeroes Y (`multiply(f, 0.0, f)`).
* Slowdown 0.997 ridden / 0.975 empty (new), 0.997 / 0.96 (old).
* Gravity 0.04 (0.005 in water).
* The whole of `stepAlongTrack`'s arithmetic: the `1e-5` out-position nudge, the
  `SQRT_OF_TWO` factor on hills, the `oldPosition.distanceToSqr(outPosition) <=
  oldPosition.distanceToSqr(newPosition)` clamp, the *pre-reassignment*
  `movementLeft = outPosition.subtract(newPosition).horizontalDistance()` leftover,
  `restAtVShape`, and the `projectYPos` floor correction.
* The `moveAlongTrack` accumulator
  `firstIteration ? newDelta.horizontalDistance() : (movementLeft += newDelta.hD() − initialStepDelta.hD())`.
* The `TrackIteration` flag semantics and the `firstIteration || movementLeft > 1e-5` exit test.
* `calculateTrackSpeed`'s Java assignment-inside-condition subtlety: `newDeltaMovement`
  **is** replaced by the slowed vector on the first iteration even when
  `lengthSqr() == 0`; only the normalize/clamp is gated.
* `calculateHaltTrackSpeed` scales **all three** components by 0.5.
* `getCurrentBlockPosOrRailBelow`'s experimental branch (`y = getY() − 0.1 − 1e-5`).

---

## 2. The single most important thing the old sim never modelled

`TrackIteration.hasBoosted`, `hasHalted` and `hasGainedSlopeSpeed` are **per-tick**, not
per-iteration. The old sim did carry these flags, but nobody drew the consequence:

> A minecart receives **at most one +0.06 boost per tick**, no matter how many powered
> rails it crosses in that tick.

Combined with `applyNaturalSlowdown`, the equilibrium is a closed form:

```
v_next = 0.06 + slowdown · v            ⇒     v_terminal = 0.06 / (1 − slowdown)
```

| Cart | slowdown | terminal speed | in m/s |
|---|---|---|---|
| empty minecart | 0.975 | **2.40 blocks/tick** | 48 |
| ridden minecart | 0.997 | **20.0 blocks/tick** (asymptotic) | 400 |
| empty chest cart (full) | 0.980 | 3.00 blocks/tick | 60 |
| empty chest cart (empty) | 0.995 | 12.0 blocks/tick | 240 |

Simulated (`t22`): an empty cart on a 100 %-powered straight converges to
**exactly 2.4000 b/t** whatever the `maxMinecartSpeed` gamerule is set to.
Powered-rail *density* does not help: every 1, 2 or 3 blocks all give 2.4000.
A ridden cart on the same track reaches 8.0 b/t after ~163 ticks (8.2 s) and
13.2 b/t after 350 ticks.

This is a **propulsion** ceiling, not a **track** ceiling — the two must not be confused,
and claim C3 confused them.

---

## 3. The NaN path

Vanilla `stepAlongTrack`:

```java
Vec3 towardsOut = outPosition.subtract(this.position()).normalize();
movement = towardsOut.scale(movement.length() / towardsOut.horizontalDistance());
```

If `towardsOut` is purely vertical or `ZERO`, `horizontalDistance()` is `0.0`, the quotient
is `Infinity` (or `NaN` if the numerator is 0), and `towardsOut.scale(Infinity)` produces
`NaN` in the zero components. `newPosition` becomes `NaN`; the guard
`this.position().distanceTo(oldPosition) < 1e-5` is `NaN < 1e-5 == false`, so
`setDeltaMovement(NaN)` is executed and **the cart's position is NaN forever** (it stops
ticking usefully, does not render, and cannot be interacted with).

The old sim short-circuited this with `if towards_out.horizontal_length() == 0.0: return
movement_left`, which *cannot* be right: it changes the return value and hides the bug.

The corrected sim reproduces the Java arithmetic exactly (`_jdiv`, `_jmul`), counts the
event in `Minecart.nan_path_hits`, returns `"NaN"` from `tick()` when the position stops
being finite, and raises if `movementLeft` itself goes non-finite (which would be an
infinite loop in vanilla).

**Empirical result:** 0 hits across every scenario in the test suite, plus
2 500 randomly generated geometrically-valid slope profiles × speeds 0.4 … 32 b/t, plus
1 500 random 2-D curve circuits. **On well-formed track the NaN path is not reachable.**
To reach it, `outPosition` and the cart position would have to coincide horizontally
while the cart is still inside the block, which the `+1e-5` nudge along `horizontalOutDirection`
is specifically there to prevent. Verdict: **a latent hazard, not an observed one.**
Mod code that teleports/sets minecart positions directly (a train coupler, for example)
should re-check `Vec3.isFinite()` after `setPos`, because that is the realistic way to
land a cart exactly on `outPosition`.

---

## 4. The omissions, assessed

| Omission | Can it change the conclusions? |
|---|---|
| `AbstractMinecart.move()` experimental double-move + `pushAndPickupEntities` | **No** for an empty cart on empty track: `pickupEntities` requires `isRideable() && !isVehicle()` **and** a non-empty entity list, so it returns `false` and the second `super.move` never runs. **Yes** if the mod couples carts — `pushOtherMinecart` under the experimental flag skips the `dot < 0.8f` facing test entirely and always applies the momentum exchange. |
| Block collision at slope tops | **No**, and here is why: `MinecartCollisionContext` empties the collision shape of (a) `currentRailPos.below()` and (b) on a slope, `currentRailPos` offset one block in the **ascending** direction — which is exactly the support block under the next rail up. `stepAlongTrack` also clamps every `move()` to at most one block (the `outPosition` clamp), so a fast cart never sweeps through more than one support at a time. Modelled and tested (`t26`): a fully supported stone staircase does not catch the cart at 2.0 b/t; an unignored wall does stop it. |
| Client-side `lerpClientPositionAndRotation` / `MinecartStep` | **No** — client visual only. It *is* where the behavior-vs-entity `getMaxSpeed` split bites (see §0.3). |
| Rotation / `setRotation` / `isFlipped` | **No** — `NewMinecartBehavior` never uses rotation to compute translation (unlike `OldMinecartBehavior`, whose `getMotionDirection` does). |
| `applyEffectsFromBlocks()` (vanilla calls it **twice** in a row — apparently a copy-paste bug) | **No** for physics; relevant only for block effects like soul sand / honey, which do not apply to rails. |
| Portals, fluids, `computeSpeed`, `checkBelowWorld` | No. |

---

## 5. Measured numbers

### 5.1 NEW behavior — track handling

Ascending-east slope, phase swept in 1/16-block steps, powered rails:

| Max speed (b/t) | derails | Y at top | `moveAlongTrack` iterations/tick |
|---|---|---|---|
| 0.4 | 0/16 | 71.100 | 2 |
| 2.0 | 0/16 | 71.100 | 4 |
| 8.0 | 0/16 | 71.100 | 9 |
| 16.0 | 0/16 | 71.100 | 17 |
| 50.0 (gamerule max) | 0/16 | 71.100 | 49 |

2 500 random valid up/down profiles × {0.4, 1, 2, 4, 8, 16, 32} b/t: **0 derails, 0 NaN.**
1 500 random 2-D circuits with 90° curves: **0 NaN**; a closed 20×20 loop is held at
16 b/t indefinitely. Descents, 3-step staircases and V-shapes all behave.

Cost scales linearly: iterations/tick ≈ speed in blocks/tick. At 50 b/t that is ~50
`stepAlongTrack` calls **per cart per tick**, each doing a block lookup and an
`Entity.move` with collision. This is the real budget limit for a high-speed rail, not
the physics.

### 5.2 NEW behavior — steady-state speeds actually achievable

| Setup | achieved |
|---|---|
| vanilla defaults (gamerule 8 → 0.4 cap), powered rail, empty | **0.46 b/t** (clamp 0.4 then +0.06) |
| gamerule raised, powered rail, empty | **2.40 b/t** — hard ceiling from §2 |
| gamerule raised, powered rail, ridden | 8.0 b/t after 163 ticks; ~20 b/t asymptote |
| plain rail, no boost | decays at ×0.975/tick |

### 5.3 CLASSIC (`OldMinecartBehavior`) — the real C2 numbers

Derail rate on 2 000 randomly generated **geometrically valid** slope profiles, random
sub-block start phase:

| Speed (b/t) | derail rate |
|---|---|
| ≤ 1.00 | **0.0 %** (0/2000 at 0.4, 0.6, 0.8, 0.9, 1.0) |
| 1.05 | 0.2 % |
| 1.20 | 1.7 % |
| 1.50 | 6.0 % |
| 2.00 | **12.1 %** |

Mechanism, confirmed by simulation:

1. `moveAlongTrack` only applies the ±1-block slope height adjust when
   `Mth.floor(getX()) − pos.getX() == exit.getX()`. Above 1.0 blocks/tick the cart can
   advance **two** block boundaries in one tick and land on air at the old Y —
   `getPos()` then returns `null`, no Y snap happens, and the cart falls off.
2. `setDeltaMovement(otherPow * (xn − pos.getX()), …)` uses the **block delta** as a
   multiplier, so crossing 2 blocks in a tick **doubles** the stored speed
   (`t36`, `velocity_inflations` counter).

Two further hard facts about classic that the original write-up missed:

* `double pow = Math.min(2.0, movement.horizontalDistance())` is **hardcoded**. Even with
  `AbstractMinecart.getMaxSpeed` mixed to 100, a classic cart on rails never moves more
  than **2.0 blocks/tick** (`t37`, measured exactly 2.0000).
* `OldMinecartBehavior.getMaxSpeed` is `isInWater() ? 0.2 : 0.4` — it **ignores the
  `maxMinecartSpeed` gamerule entirely** (the gamerule is gated behind the
  `minecart_improvements` feature flag). And `getKnownMovement` re-clamps to ±0.4 for
  anything that reads the cart's motion (passengers, the client).
* Classic's stored velocity legitimately grows to **1.5** on powered rails
  (`0.96·v + 0.06`) while the cart still only *moves* 0.4/tick — that is vanilla, not a
  sim bug (`t32`).

---

## 6. Verdict on the claims

### C1 — “The NEW movement system handles 2.0 b/t and even 8.0 b/t on an ascending slope cleanly.”
**CONFIRMED**, and stronger than claimed. It is clean at every sub-block phase from 0.4
up to 50.0 b/t (the gamerule ceiling), on ascents, descents, multi-step staircases and
90° curves, with correct Y at the top and no NaN. *But* the original sim's 10-iteration
loop cap meant it was never actually proving this — at 8.0 b/t the loop needs 9
iterations and at 16 b/t it needs 17, so the old sim was silently discarding movement.
The claim was right; the evidence for it was not.

### C2 — “The OLD movement breaks above ~1 block/tick.”
**CONFIRMED IN MECHANISM, AMENDED IN STRENGTH.** Both named mechanisms are real and are
now reproduced by `minecart_sim_classic.py`. Corrections:
* The threshold is **exactly 1.0 blocks/tick**, not "~1" — below that a tick can never
  skip a block boundary, and the phase sweep finds **zero** failures at 1.00.
* Above 1.0 the failure is **phase-dependent, not certain**: ~1.7 % of profiles at
  1.2 b/t, ~12 % at 2.0 b/t. The original claim "the 5x golden cart (2.0/tick) derails
  on slopes" is an over-statement — it derails *eventually*, on about one slope in eight.
  For a mod that is still fatal (a rail line has many slopes), but the sim should not
  have asserted certainty it had not measured.
* Two facts the claim omitted, both stronger than what it did say: classic's on-rail
  movement is hardcoded to ≤ 2.0 b/t, and `OldMinecartBehavior.getMaxSpeed` ignores the
  gamerule, so classic simply cannot be a high-speed system under any hook.

### C3 — “Therefore a 5x cart (2.0 b/t) must use the new behavior, and a 20x rail (8.0 b/t) is viable with it.”
**FIRST HALF CONFIRMED. SECOND HALF REFUTED AS WRITTEN, AMENDED.**

* "A 5x cart must use the new behavior" — **confirmed**, twice over: classic derails at
  2.0 b/t on ~12 % of slope crossings *and* is hardcapped at 2.0 anyway.
* "A 20x rail (8.0 b/t) is viable" — the **track code** is viable (C1). The **propulsion
  is not**: with vanilla powered rails an *empty* cart's terminal speed is
  **2.40 blocks/tick**, because `TrackIteration.hasBoosted` limits the cart to one +0.06
  per tick regardless of how many boosters it crosses. Laying more powered rail changes
  nothing. To hold 8.0 b/t on an empty cart you need **+0.20 per tick** of boost, i.e.
  a custom booster ~3.4× vanilla, or a slowdown factor of ≥ 0.9925 for the high-speed
  cart, or direct velocity assignment. A *ridden* cart (0.997) does reach 8.0 b/t on
  vanilla powered rail — but only after ~163 ticks (8.2 s) of runway, ~1 100 blocks.

---

## 7. What the mod design should account for

1. **Boost is once per tick.** Any "high-speed rail" must raise the per-tick impulse or
   lower the per-tick friction; booster *density* is irrelevant. Recommended levers, in
   order of least surprise: (a) a custom rail block whose boost is
   `v·(1−slowdown) + headroom` so terminal speed is by construction the design speed;
   (b) a per-cart `getSlowdownFactor` override.
2. **Braking is also once per tick.** An unpowered powered-rail only halves the speed
   **once** per tick, so at 8 b/t a cart crossing eight brake rails is only halved once
   — braking distance grows quadratically with speed. Design the stopping section
   accordingly, or the mod's brakes will be useless exactly when they matter.
3. **Slope slide is also once per tick.** Long ramps do not accumulate slide per block at
   speed; a 20-block ramp taken at 8 b/t gets ~3 applications total, not 20. Slopes are
   effectively free at high speed — good for feasibility, bad for "hills cost energy" design.
4. **Hook `NewMinecartBehavior.getMaxSpeed`, not just the entity method**, so the
   client-side lerp step weights scale too (§0.3). And check whether you actually need a
   mixin at all: `/gamerule maxMinecartSpeed 1000` is already 50 b/t.
5. **Curves do not slow carts down and do not derail them** — a 16 b/t cart takes a 90°
   corner instantly with no speed loss. If the mod wants speed limits on curves it has to
   add them; vanilla will happily whip a player around a right angle at 320 m/s.
6. **CPU, not physics, is the limit.** `moveAlongTrack` iterations ≈ blocks/tick. A 10-cart
   train at 8 b/t is ~90 `stepAlongTrack` calls/tick with block lookups and AABB collision;
   at 50 b/t it is ~500. Budget for it.
7. **NaN is reachable in principle** if `stepAlongTrack` ever sees `outPosition` exactly
   at the cart's horizontal position. Not observed on well-formed track, but mod code that
   sets minecart positions directly should validate `Vec3.isFinite()` afterwards.
8. **Per-subclass overrides matter.** `MinecartFurnace` halves max speed;
   `AbstractMinecartContainer` replaces the slowdown factor with
   `0.98 + 0.001·(15 − comparator fill)` (full chest → 0.980, empty chest → 0.995 → a
   12 b/t terminal). A "one speed multiplier" model of the game is wrong.
9. **The default 26.2 world uses `OldMinecartBehavior`.** Everything above about the new
   behavior is conditional on `minecart_improvements` being enabled. If the mod ships a
   speed system, it must either force that feature flag or refuse to run.

---

## 8. API changes in `tools/minecart_sim.py`

Fully backwards compatible for existing callers (`World`, `Minecart`, `build_track`,
`V3`, `exits`, `is_decending`, `slope_case`, the six shape constants). Additions:

* shapes `SE, SW, NW, NE`; sets `CURVES`, `ALL_SHAPES`; helper `is_slope()`
* `World.set_plain_rail(x,y,z,shape)`, `World.set_solid(x,y,z)`, `World.is_solid(pos)`,
  `World.has_any_solid()`
* `World.state()` now returns a **4-tuple** `(shape, powered, conductor, solid)`.
  Indices 0–2 are unchanged, so `b[0]/b[1]/b[2]` code keeps working.
* `Minecart(..., behavior_max_speed=None, in_water=False)`
* `Minecart` fields: `derailed`, `nan_path_hits`, `max_iterations`, `collision_hits`,
  `iteration_cap`, `on_ground`, `horizontal_collision`, `vertical_collision`
* `Minecart.tick(trace=False)` returns `"NaN"` (previously it also could) or `None`
* `Vec3`-named aliases on `V3`: `horizontalDistance`, `horizontalDistanceSqr`, `lengthSqr`,
  `add(x,y,z)`, `multiply(sx,sy,sz)`, `is_finite()`
* module constants `GRAVITY`, `GRAVITY_IN_WATER`, `SQRT_OF_TWO` (`SQRT2` kept as an alias),
  `EPS`, `ON_RAIL_Y_OFFSET`, `OPPOSING_SLOPES_REST_AT_SPEED_THRESHOLD`
* `build_track()` now spawns the demo cart at `z = 0.5` (rail centre) instead of `z = 0`.

Run the suite with `python3 tools/test_minecart_sim.py` — 38/38 passing.
