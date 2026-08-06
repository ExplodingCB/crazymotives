# TRAINS.md — Minecart Coupling ("Trains") for Minecraft 26.2 / Fabric

Implementation spec for coupling minecarts into trains, and for making furnace and chest
minecarts genuinely useful through chaining.

**Status:** design validated in simulation. Every constant in this document is backed by a
scenario in `tools/train_sim.py` (built on `tools/minecart_sim.py`, the audited port of
26.2's `NewMinecartBehavior`). Scenario tags like `[S3]` refer to that file; run
`python3 tools/train_sim.py` to reproduce every number below.

**Prerequisite:** the mod already forces `NewMinecartBehavior` (the `minecart_improvements`
feature flag path). None of this works on `OldMinecartBehavior`, which breaks above
~1 block/tick. See `DESIGN.md` §0.

---

## 0. Executive summary

| Question | Answer |
|---|---|
| How is a link stored? | `UUID` in save data (authoritative) + `int` entity id in synched entity data (client only) |
| What is the solver? | **Rigid body along arc length**: one scalar train speed from a mass-weighted force sum + a small per-cart proportional arc-length trim. **Not** a spring. |
| Does a 10-cart train hold at 8 blocks/tick? | **Yes.** Max gap error **0.44 blocks** under heavy synthetic disturbance (0.05 b/t of gaussian noise injected into every cart every tick), and exactly **0.00** without. A 32-cart train measures 0.48 — no worse. `[S8]` |
| Does a spring hold? | No. A 32-cart spring chain reaches 15.8 blocks of error and snaps 13 couplings under the same disturbance. `[S13]` |
| Furnace balance | ~**1 fuelled furnace cart per 2.5 full chest wagons** to hold the speed cap. `[S3]` |
| Fuel | ~1800 blocks per coal at 2.0 b/t, ~600 at 8.0 b/t. `[S11]` |
| Biggest engine hazard | `NewMinecartBehavior.moveAlongTrack` has **no iteration cap**. A diverged solver hangs the server thread. `[S2]` |

---

## 1. Why not a spring

The brief proposed:

```
targetSpeed = leaderSpeed
gap         = distanceAlongTrack(leader, follower)
v           = clamp(targetSpeed + k*(gap - restLength), ±maxSpeed)
```

This is a **second-order loop in series**, N of them chained. It was implemented as
`solver="spring"` in `train_sim.py` and measured against the alternative. It fails on four
counts:

1. **Errors compound down the consist.** In a 32-cart train the mean absolute error of the
   last 8 couplings is **5.01×** that of the first 8 (0.6192 vs 0.1236 blocks); the rigid solver's ratio is **0.77** (0.0536 vs 0.0695).
   The spring's disturbance propagates as a wave that amplifies with N. `[S13]`
2. **It tears long trains apart.** Same 32-cart test: peak error **15.84 blocks**, **13
   couplings past `BREAK_DIST`**. Rigid, identical consist and identical noise: **0.48
   blocks, zero breaks**. `[S13]`
3. **`leaderSpeed` is the wrong feed-forward.** Each cart runs vanilla
   `calculateTrackSpeed` independently, so a slope, a powered rail or a container-drag
   difference gives neighbouring carts genuinely different speeds and the spring spends
   all its authority fighting physics that should never have been applied per-cart.
4. **`distanceTo` is the wrong metric.** Chord distance shrinks through a corner —
   measured **1.058** for a nominal 1.20 through a 90° corner. A chord-based spring reads
   every corner as "too close" and brakes the follower for no physical reason. `[S6]`

### The right primitive

Carts on rails have **one degree of freedom**. A rigidly coupled set of them therefore has
**one** degree of freedom in total, not N. The coupled speed is a *train-level scalar*, and
the per-cart direction is a *local* property of the rail. So:

* compute **one** speed for the whole consist from a mass-weighted force sum,
* give every cart that same scalar speed along its own rail direction,
* **suppress** vanilla's per-cart speed shaping while coupled (it has already been applied
  at train level; re-applying it per cart is exactly what tears a train apart),
* add a **small proportional trim** on arc-length error to mop up discretisation residue.

Gap error then comes only from numerical noise, never from dynamics. That is why the trim
gain can be small and why the result is unconditionally stable in the length of the train.

Evidence, 8-cart loaded consist at 2.0 b/t, with and without a 0.05 b/t per-cart
disturbance `[S1]`:

```
solver   disturb   maxErr    osc(p2p)   chord range
none     0.00      18.499    0.113      [0.15, 17.30]   <- no train at all
spring   0.00       0.000    0.000      [1.20, 1.20]
spring   0.05       0.785    0.855      [0.42,  1.37]
rigid    0.00       0.000    0.000      [1.20, 1.20]
rigid    0.05       0.347    0.584      [0.85,  1.50]
```

---

## 2. Data model

### 2.1 What is stored

Each cart holds **at most one link forward and at most one link backward**. That single
invariant makes loops and forks structurally impossible without a graph walk.

```java
public interface CoupledCart {                 // duck interface, mixed into AbstractMinecart
    @Nullable UUID  gm$getFrontUuid();         // the cart AHEAD of this one
    @Nullable UUID  gm$getBackUuid();          // the cart BEHIND this one
    void            gm$setFrontUuid(@Nullable UUID u);
    void            gm$setBackUuid(@Nullable UUID u);

    double          gm$getArcLength();         // signed horizontal arc length accumulator
    void            gm$setArcLength(double s);
    double          gm$getRestLength();        // locked in at coupling time
    void            gm$setRestLength(double r);

    @Nullable Vec3  gm$getForward();           // cached forward direction (hysteresis)
    void            gm$setForward(@Nullable Vec3 v);

    @Nullable Train gm$getTrain();             // transient, rebuilt each tick
    void            gm$setTrain(@Nullable Train t);
}
```

### 2.2 Persistence — `ValueInput` / `ValueOutput` (26.2 style)

`AbstractMinecart.readAdditionalSaveData` / `addAdditionalSaveData` use the 26.2
`ValueInput`/`ValueOutput` API (verified in the decompile: `input.getIntOr("DisplayOffset",
…)`, `output.putBoolean("FlippedRotation", …)`). Mix in at `TAIL`:

```java
@Inject(method = "addAdditionalSaveData", at = @At("TAIL"))
private void gm$saveCoupling(ValueOutput out, CallbackInfo ci) {
    if (frontUuid != null) out.store("gmCoupledFront", UUIDUtil.CODEC, frontUuid);
    if (backUuid  != null) out.store("gmCoupledBack",  UUIDUtil.CODEC, backUuid);
    out.putDouble("gmArcLength",  arcLength);
    out.putDouble("gmRestLength", restLength);
}

@Inject(method = "readAdditionalSaveData", at = @At("TAIL"))
private void gm$loadCoupling(ValueInput in, CallbackInfo ci) {
    frontUuid  = in.read("gmCoupledFront", UUIDUtil.CODEC).orElse(null);
    backUuid   = in.read("gmCoupledBack",  UUIDUtil.CODEC).orElse(null);
    arcLength  = in.getDoubleOr("gmArcLength",  0.0);
    restLength = in.getDoubleOr("gmRestLength", REST_LENGTH);
}
```

**UUID, not entity id.** Network entity ids are reassigned on every load; UUIDs are not.
Chunk unload, server restart and `/reload` are all handled for free.

### 2.3 Client sync — synched entity data

The client needs to know *which entity* to draw a coupler chain to, and it needs it as a
network id it can actually resolve. Follow the `AbstractMinecart.DATA_ID_*` pattern:

```java
private static final EntityDataAccessor<Integer> DATA_COUPLED_FRONT_ID =
    SynchedEntityData.defineId(AbstractMinecart.class, EntityDataSerializers.INT);
```

* the server resolves `frontUuid -> Entity` and writes `entity.getId()` (or `-1`);
* it rewrites the value only when it changes, so this costs nothing on a steady train;
* the client renderer does `level.getEntity(id)`; if the partner is not tracked (out of
  range) it simply draws no chain, which is correct.

Do **not** sync the UUID. `ClientLevel` cannot cheaply resolve a UUID, and the int is
exactly what the renderer needs.

**Why not a Fabric data attachment?** `AttachmentType` with `.persistent()` and
`.syncWith()` would remove the save/sync boilerplate. It is a legitimate alternative. It
was rejected here because:
* the mod must couple **vanilla** `MinecartFurnace` / `MinecartChest` instances, so a mixin
  into `AbstractMinecart` is needed anyway (for `getMaxSpeed`, `calculateTrackSpeed`,
  `push`, `moveAlongTrack`);
* attachment sync timing is a separate packet path from `SynchedEntityData`, so the chain
  can lag the cart it is attached to by a tick;
* the per-tick hot path (arc length, forward vector, train pointer) must be plain fields on
  the entity, not a map lookup.
Use the mixin. Keep attachments for cold, non-hot-path data if you want them elsewhere.

### 2.4 Structural invariants

| Invariant | Enforced by |
|---|---|
| ≤ 1 cart in front, ≤ 1 behind | the field shape itself |
| no loops | forward walk from the candidate leader, bounded by `MAX_TRAIN_LENGTH`, must not reach self |
| no forks | `a.back == null && b.front == null` is required to couple |
| both links agree | couple/uncouple always write **both** ends in one operation |
| same dimension | `a.level() == b.level()` checked at couple time; portals **uncouple** (§7.6) |
| bounded length | `MAX_TRAIN_LENGTH = 32` |

### 2.5 Runtime train assembly

`Train` is a transient object, never serialised:

```java
final class Train {
    List<AbstractMinecart> carts;   // head (front of travel) first
    double v;                       // the one scalar speed, blocks/tick
    double mass, resistance, cap;
    int    engines;
}
```

Rebuilt at the start of each server tick by walking from every cart that has
`front == null` (i.e. every head). Cost is O(carts), and it is rebuilt rather than cached so
that a cart being removed, unloaded, killed or teleported cannot leave a stale reference.

---

## 3. Interaction

### 3.1 The Coupler item

```
recipe:  iron ingot   chain   iron ingot        -> 2 couplers
```

* **Right-click cart A** → "select" A. Store `A.getUUID()` in the stack's data component
  (`DataComponents`-style custom component, or simply the item's `CustomData`), plus the
  dimension key. Play `BLOCK_CHAIN_PLACE`, show an action-bar message.
* **Right-click cart B** → attempt `couple(A, B)`.
* **Shift-right-click any cart** → uncouple **both** of its links, drop nothing (the
  coupler item is reusable), play `BLOCK_CHAIN_BREAK`.
* **Shift-right-click empty air** → clear the selection.

Direction is inferred, not asked for: whichever of A/B is further along the current
direction of travel becomes the leader, or if both are stopped, whichever the player
clicked first becomes the leader. Show it in the action bar so it is never a surprise.

### 3.2 `couple(a, b)` — the full validation list

```java
static CoupleResult couple(AbstractMinecart a, AbstractMinecart b) {
    if (a == b)                                   return SAME_CART;
    if (a.level() != b.level())                   return DIFFERENT_DIMENSION;
    double d = a.position().distanceTo(b.position());
    if (d > MAX_COUPLE_DIST)                      return TOO_FAR;        // 2.00 blocks
    if (d < 0.50)                                 return TOO_CLOSE;
    if (a.back != null || b.front != null)        return ALREADY_COUPLED;
    if (trainLength(a) + trainLength(b) > MAX_TRAIN_LENGTH) return TRAIN_TOO_LONG;
    if (walkForward(b).contains(a))               return WOULD_LOOP;
    if (!bothOnRails(a, b))                       return NOT_ON_RAILS;
    if (!sameRailLine(a, b))                      return NOT_ALIGNED;    // §3.3

    a.setBack(b.getUUID());
    b.setFront(a.getUUID());
    b.setRestLength(Mth.clamp(d, 1.00, MAX_COUPLE_DIST));   // <- lock in actual spacing
    b.setArcLength(a.getArcLength() - b.getRestLength());   // <- zero initial error
    return OK;
}
```

Two details that matter more than they look:

* **`restLength` is locked in from the actual spacing at coupling time**, clamped to
  `[1.00, MAX_COUPLE_DIST]`. The coupler therefore never yanks two carts together — a
  jerk that would be both ugly and a shove into the trim loop's escalation path.
* **`arcLength` is seeded so the initial error is exactly zero.** No startup transient.

### 3.3 `sameRailLine`

Reject coupling two carts that are near each other but not on the same track (e.g. on
parallel lines a block apart). Cheap check: walk the rail graph from `a`'s rail position up
to `ceil(MAX_COUPLE_DIST) + 1` blocks and require `b`'s rail position to be reachable.
Reuse the same walk for a station's "scan the whole train" feature (§6).

### 3.4 Failure feedback

Every rejection gets a distinct translated action-bar message and
`SoundEvents.ITEM_BREAK`-style negative sound. Silent failure on a coupler is the single
most confusing thing a rail mod can do.

```
gm.couple.too_far          "Too far apart — carts must be within 2 blocks"
gm.couple.already          "That cart is already coupled on this end"
gm.couple.loop             "That would make a loop"
gm.couple.too_long         "Trains are limited to 32 carts"
gm.couple.not_aligned      "Those carts are not on the same track"
gm.couple.dimension        "Carts must be in the same dimension"
```

### 3.5 Alternative without an item

Shift-right-click cart A with an **empty hand**, then cart B, does the same thing. Keep it
as a config-gated convenience; the item is the discoverable path and the recipe is the
progression gate.

---

## 4. The per-tick algorithm

### 4.1 Tick order — the thing that will bite you

Entities tick in `ServerLevel`'s entity list order, which is **not** train order. If a
follower ticks before its leader, its measurement is one extra tick stale. `[S2]` measures
exactly what that costs: at `K_TRIM = 1.0` the loop goes from *deadbeat* (recovers a
0.6-block yank in a single tick) to *divergent* (88 blocks of oscillation).

**Do not rely on entity tick order.** Run the solver from a single place, per level:

```java
ServerTickEvents.START_WORLD_TICK.register(TrainManager::preTick);   // before entities
ServerTickEvents.END_WORLD_TICK  .register(TrainManager::postTick);  // after entities
```

* **`preTick`** rebuilds every `Train`, computes the one scalar speed, computes each cart's
  trim, and writes `setDeltaMovement` on every coupled cart.
* Each cart then ticks **normally**, in whatever order the game likes. It runs the real
  `moveAlongTrack`, so it follows curves, triggers activator and detector rails, applies
  block effects, produces `lerpSteps` for client interpolation, and updates its own
  rotation. The mod does not reimplement any of that.
* **`postTick`** accumulates each cart's arc length from the distance it actually moved and
  runs the coupling-integrity checks.

Because the whole solver runs in one pass with one consistent snapshot, entity tick order
becomes irrelevant. Measurement latency is a clean, constant **1 tick**.

### 4.2 Suppressing vanilla per-cart speed shaping

While a cart is coupled, `calculateTrackSpeed` must return the commanded velocity
unmodified. Everything it would have done has already been applied at train level.

```java
@Mixin(NewMinecartBehavior.class)
abstract class NewMinecartBehaviorMixin {
    @Inject(method = "calculateTrackSpeed", at = @At("HEAD"), cancellable = true)
    private void gm$passthroughWhenCoupled(ServerLevel level, Vec3 deltaMovement,
            NewMinecartBehavior.TrackIteration it, BlockPos pos, BlockState state,
            RailShape shape, CallbackInfoReturnable<Vec3> cir) {
        if (((CoupledCart) this.minecart).gm$getTrain() != null) {
            cir.setReturnValue(deltaMovement);   // the train already did all of this
        }
    }
}
```

`calculateTrackSpeed` is `private`, so target it by name with a mixin `@Inject` (or make it
public with an accessor mixin). If a future mapping change makes that fragile, the fallback
is to `@Redirect` the single call site inside `moveAlongTrack`.

Note this also disables the vanilla **halt**, **boost**, **slope** and **max-speed clamp**
per cart — all four are re-implemented at train level in §4.4 with the same constants, so
behaviour is preserved and the train stays exactly rigid.

### 4.3 Arc length

```
s  :  signed cumulative HORIZONTAL path length along the track
```

**Horizontal, not 3-D.** `NewMinecartBehavior.stepAlongTrack` moves
`movementLeft * SQRT_OF_TWO` in 3-D on a slope, i.e. it conserves *horizontal* distance
across slope transitions. Horizontal arc length is therefore the invariant the engine
itself already maintains.

**Sign against the train's forward direction, not the cart's velocity.** This is the single
subtlest bug in the whole design. `stepAlongTrack` always rewrites `deltaMovement` to point
the way the cart actually moved. A cart that was deliberately commanded a *negative* speed
(to close a gap it overshot) would therefore record its reverse motion as forward progress.
Measured consequence: cart 6 of a 10-cart train drifted **3.1 blocks** of arc length out of
sync with its real position, then overtook cart 7 and the consist exploded to 47 blocks of
error.

```java
// TrainManager.postTick, per cart
Vec3 moved = cart.position().subtract(prevTickPos);
double h   = moved.horizontalDistance();
if (h > 1.0E-9) {
    Vec3 fwd = ((CoupledCart) cart).gm$getForward();       // §4.5
    double sign = moved.dot(fwd) >= 0 ? 1.0 : -1.0;
    arcLength += sign * h;
}
```

Per-tick accumulation (chord over the whole tick) is adequate on straight and sloped track.
For maximum fidelity through corners at 8 blocks/tick, accumulate per **sub-step** instead
by injecting at the `TAIL` of `NewMinecartBehavior.stepAlongTrack` — the engine already
iterates once per rail block, so sub-step resolution is ~1 block for free. The simulator
accumulates per sub-step; the measured difference on the S6 chicane is under 0.01 blocks.

`s` is a free-running `double`. Only differences matter. It is stored in save data so that
a chunk reload does not reset a train's internal geometry.

### 4.4 The train-level force model

Vanilla applies each of the following **at most once per tick** — the
`TrackIteration.hasGainedSlopeSpeed` / `hasHalted` / `hasBoosted` flags guarantee it — and
in this order. The train model mirrors that order exactly, mass-weighted:

> **a_train = Σ(mᵢ · aᵢ) / Σ(mᵢ)**, where `aᵢ` is exactly what vanilla would do to cart `i`
> alone. This is just Newton's second law for a rigid body of parts, and it is what makes
> the model both physically correct and *feel* like vanilla.

```java
double step(Train tr, double v) {
    double M    = tr.mass;                       // Σ mᵢ
    double vmax = tr.cap;                        // min over carts of the cart's own cap

    // (1) slope — vanilla adds max(0.0078125, |v|*0.02) DOWNHILL
    double slide = Math.max(0.0078125, Math.abs(v) * 0.02);
    double sg = 0;
    for (var c : tr.carts) sg += mass(c) * (-gradient(c) * slide);   // grad +1 climbing
    v += sg / M;

    // (2) halt — an unpowered POWERED RAIL
    double halting = 0;
    for (var c : tr.carts) if (isUnpoweredPoweredRail(c)) halting += mass(c);
    boolean braking = halting > 0;
    if (braking) {
        v *= 1.0 - (1.0 - BRAKE_KEEP) * (halting / M) * 2.0;   // BRAKE_KEEP = 0.75
        if (Math.abs(v) < 0.03) v = 0.0;                       // vanilla's floor
    }

    // (3) natural slowdown, mass-weighted, then clamp
    double keep = 0;
    for (var c : tr.carts) keep += mass(c) * slowdownKeep(c);
    v *= keep / M;
    v = Mth.clamp(v, -vmax, vmax);

    // (4) powered-rail boost — +0.06 per boosted cart, mass-weighted
    double boosted = 0;
    for (var c : tr.carts) if (isPoweredPoweredRail(c)) boosted += mass(c);
    if (boosted > 0 && Math.abs(v) > 0.01) v += 0.06 * (boosted / M) * Math.signum(v);

    // (5) MOD — tractive effort
    if (!(braking && BRAKE_CUTS_TRACTION)) v += tr.engines * engineForce(tr) / M;

    return Mth.clamp(v, -vmax, vmax);
}
```

Two consequences worth stating out loud, because they are *features*:

* A powered rail under **one** cart of a 10-cart train accelerates the whole train by
  `0.06/10`. Powered-rail-driven trains therefore need long booster sections — which is
  precisely the gameplay reason to want a furnace locomotive.
* Only the part of the train actually on a hill pulls back, so a long train visibly **sags
  as it crests**, for free, with zero special-case code. `[S5]`

`slowdownKeep(c)` is the cart's own vanilla retention factor:

| cart | keep / tick | drag `1-keep` |
|---|---|---|
| plain or furnace, empty | 0.975 | 0.0250 |
| ridden | 0.997 | 0.0030 |
| chest cart, **empty** | 0.995 × 0.975 = **0.9701** | 0.0299 |
| chest cart, **full** | 0.980 × 0.975 = **0.9555** | 0.0445 |

(from `AbstractMinecartContainer.applyNaturalSlowdown`:
`keep = 0.98f + 0.001f * (15 - comparatorSignal)`, then
`AbstractMinecart.applyNaturalSlowdown` multiplies by `getSlowdownFactor()`.)

### 4.5 Direction — `forward()` and `heading()`

```java
// forward(): unit horizontal vector pointing at the FRONT of the train.
// WITH HYSTERESIS — a cart may never invert its notion of forward in one tick.
Vec3 forward(AbstractMinecart c) {
    Vec3 cand = null;
    if (c.front != null) cand = horizNorm(c.front.position().subtract(c.position()));
    if (cand == null && c.back != null) cand = horizNorm(c.position().subtract(c.back.position()));
    if (cand == null) cand = horizNorm(c.getDeltaMovement());
    if (cand == null) cand = c.cachedForward != null ? c.cachedForward : new Vec3(1,0,0);
    if (c.cachedForward != null && cand.dot(c.cachedForward) < 0) return c.cachedForward;
    c.cachedForward = cand;
    return cand;
}

// heading(): unit rail direction, SIGN-LOCKED to forward().
Vec3 heading(AbstractMinecart c) {
    Vec3 fwd = forward(c);
    Vec3 h   = c.getDeltaMovement().horizontal();
    if (h.length() <= 1.0E-5) return fwd;
    Vec3 d = h.normalize();
    return d.dot(fwd) >= 0 ? d : d.scale(-1);
}
```

Why not just `normalize(deltaMovement)`? Because when `|v| ≈ 0` any disturbance flips a
single follower's sign and it then drives **backwards inside its own train**. Measured: 47
blocks of gap error within 100 ticks. `[S8]`

Why hysteresis on `forward()`? Because if two carts ever do swap places, the geometric
`front - self` vector inverts for *both* of them and the inversion cascades down the
consist. Hysteresis makes that unrecoverable state unreachable.

Taking the *direction* from the cart's own velocity and only the *sign* from the coupling
geometry is what makes followers track curves correctly with no path buffer at all.

### 4.6 The trim

```java
double vmax     = tr.cap;
double trimMax  = V_TRIM_MAX_FRAC * vmax;                  // 0.25 * cap

for (int i = 0; i < tr.carts.size(); i++) {
    var c = tr.carts.get(i);
    double cmd;
    if (i == 0) {
        cmd = tr.v;                                        // the head just gets the answer
    } else {
        double err = (arc(c.front) - restH(c)) - arc(c);   // + == follower is too far BEHIND
        if (Math.abs(err) < DEADBAND) err = 0;             // 0.01 blocks

        double lim = trimMax;
        if (Math.abs(err) > HARD_ERR) lim = Math.max(trimMax, Math.abs(err));  // escalate

        double trim = Mth.clamp(K_TRIM * err, -lim, lim);

        // NOTE the bound is vmax + lim, NOT vmax. A follower that falls behind while the
        // train is AT its cap must be allowed to briefly exceed the cap, or the trim can
        // only ever slow carts down and gaps become permanent.
        double bound = Math.min(vmax + lim, CMD_ABS_MAX_FRAC * vmax);   // 2.0 * cap
        cmd = Mth.clamp(tr.v + trim, -bound, bound);
    }
    c.setDeltaMovement(heading(c).scale(cmd));             // direction kept, magnitude set
}
```

Three guards, each of which was added because the simulation broke without it:

* **`err` may drive the command above `vmax`.** Without this a train cruising at its cap can
  never close a gap. Found in `[S1]`.
* **`HARD_ERR` authority escalation.** Beyond half a rest length the trim gets whatever
  authority it needs to close the gap in one tick, so two carts can never overtake. The
  escalated command is still delivered through `stepAlongTrack`, so the cart stays on the
  rail. **A raw `setPos()` teleport here is not safe** — on a slope it pushes the cart off
  the track entirely (measured: chord blew from 1.20 to 12.4 blocks). `[S5]`
* **`CMD_ABS_MAX_FRAC` absolute clamp.** See §8.1. Non-negotiable.

### 4.7 Rest length on slopes

`restH(c)` returns the *horizontal* rest length, and the recommendation is that it is simply
the constant `restLength`.

On a 45° slope that means the 3-D chord between two carts stretches to
`1.20 × √2 = 1.697`. This is purely cosmetic — the coupler renderer draws a longer chain —
and it costs **zero** constraint error: `[S5]` measures `maxErr = 0.0000` on every consist
through a 40-block climb.

The geometrically prettier alternative, holding the 3-D chord constant with
`rest_h = √(REST² − Δy²)`, is implemented behind `C.RIGID_3D_COUPLER` in the simulator and
is **not recommended**: it steps the target by 0.35 blocks at every slope entry, which
measured a 0.6-block transient and tripped the `HARD_ERR` escalation on *every hill*.

---

## 5. Propulsion and mass — making furnace and chest carts useful

### 5.1 The model

```
mass(cart)        = 1.00
                  + 2.00 * cargoFill        (chest carts; cargoFill = comparator/15)
                  + 0.50                    (furnace carts — the boiler)
                  + 0.75 * passengers

resistance R      = Σ mᵢ * (1 - keepᵢ)      ("keep" from the table in §4.4)

F_ENGINE          = 0.37 * trainCap         per FUELLED furnace cart
                                            (tier-scaled, so the balance is identical
                                             at every speed tier)

top speed         v_top = min(trainCap, nEngines * F_ENGINE / R)
initial accel     a₀    = nEngines * F_ENGINE / M
```

`v_top` is not a clamp anyone writes — it is the fixed point of the force balance in §4.4.
The simulator confirms the closed form matches to three decimals on every consist. `[S3]`

### 5.2 The numbers (gold tier, cap 2.0 b/t) `[S3]`

| consist | mass | R | engines | a₀ | v_top | % of cap | ticks to 90% |
|---|---|---|---|---|---|---|---|
| 1 engine solo | 1.5 | 0.0375 | 1 | 0.493 | 2.000 | 100 % | 3 |
| 1 eng + 3 empty wagons | 4.5 | 0.1271 | 1 | 0.164 | 2.000 | 100 % | 12 |
| 1 eng + 5 empty wagons | 6.5 | 0.1869 | 1 | 0.114 | 2.000 | 100 % | 20 |
| **1 eng + 5 FULL wagons** | 16.5 | 0.7050 | 1 | 0.045 | **1.050** | **52 %** | 52 |
| **2 eng + 5 FULL wagons** | 18.0 | 0.7425 | 2 | 0.082 | **1.993** | **100 %** | 54 |
| 3 eng + 5 FULL wagons | 19.5 | 0.7800 | 3 | 0.114 | 2.000 | 100 % | 24 |
| 2 eng + 10 FULL wagons | 33.0 | 1.4100 | 2 | 0.045 | 1.050 | 52 % | 52 |
| 3 eng + 10 FULL wagons | 34.5 | 1.4475 | 3 | 0.064 | 1.534 | 77 % | 53 |
| **4 eng + 10 FULL wagons** | 36.0 | 1.4850 | 4 | 0.082 | **1.993** | **100 %** | 54 |

**A 5-wagon loaded train needs 2 furnace carts. A 10-wagon one needs 4.** Roughly one
engine per 2.5 loaded wagons — exactly the intended feel.

The reason it works out so legibly is that **cargo hurts twice**: a full chest cart is 3×
the mass *and* 1.78× the drag of an empty one, so its resistance `mᵢ(1-keepᵢ) = 0.1335` is
**3.6×** an engine's `0.0375`. Empty wagons are nearly free (`0.0299`), so an empty train
runs at full speed on one engine and a loaded one does not. Load your chests and you feel it
immediately.

### 5.3 Tier scaling

`F_ENGINE = 0.37 × trainCap` keeps the whole table identical at every tier: an 8.0 b/t
netherite express also needs 2 engines for 5 loaded wagons — but they must be *netherite-tier
engines*. This implies an **engine tier** that matches the cart tier (a "blast furnace cart"
line, or simply the same tier ladder applied to furnace carts). If you would rather keep a
single engine type, set `ENGINE_FORCE_FLAT = 0.74` and accept that high-tier trains need
proportionally more locomotives — also a defensible design, just a different one.

### 5.4 Fuel

```
burn per tick     = FUEL_IDLE (1.0) + FUEL_WORK (2.0) * F_ENGINE * |v|
1 coal            = 3600 fuel ticks       (MinecartFurnace.FUEL_TICKS_PER_ITEM)
tank              = 32000 fuel ticks      (MinecartFurnace.MAX_FUEL_TICKS) ≈ 8.9 coal
```

Closed form: `blocks per coal ≈ 3600 / (FUEL_WORK · ENGINE_FORCE_PER_CAP · cap) = 4865/cap`.

| consist | cap | v_top | burn/tick | seconds/coal | blocks/coal | blocks/tank |
|---|---|---|---|---|---|---|
| 1 engine solo | 2.0 | 2.000 | 3.96 | 45 | 1818 | 16162 |
| 2 eng + 5 FULL | 2.0 | 1.993 | 3.95 | 46 | 1817 | 16148 |
| 4 eng + 10 FULL | 2.0 | 1.993 | 3.95 | 46 | 1817 | 16148 |
| 2 eng + 5 FULL | 8.0 | 7.973 | 48.20 | 4 | 595 | 5293 |
| 8 eng + 10 FULL | 8.0 | 8.000 | 48.36 | 4 | 596 | 5294 |
| **parked but lit** | 2.0 | 0.000 | 1.00 | 180 | 0 | 0 |

Three properties that make this good design rather than just arithmetic:

* **Speed costs fuel.** 4× the speed costs 3× the fuel per block.
* **Load does not cost fuel per engine.** More cargo needs more engines, and each engine
  burns the same, so fuel scales with the *fleet*, not with the tonne-kilometre. Adding a
  locomotive is a clean, legible decision with a clean, legible cost.
* **Idling costs.** A parked but lit locomotive still burns 1 tick/tick, i.e. one coal every
  three minutes. Dispatch, don't idle.

Keep vanilla's `ItemTags.FURNACE_MINECART_FUEL` and the existing right-click-to-fuel
interaction; only the *consumption rate* changes.

### 5.5 What must be overridden on `MinecartFurnace`

```java
// vanilla: return this.isInWater() ? super.getMaxSpeed(level) * 0.75
//                                  : super.getMaxSpeed(level) * 0.5;
```

**A vanilla furnace cart is capped at half speed.** Left alone, the locomotive is the
slowest vehicle in its own train and permanently drags on it. `[S14]` shows the uncoupled
control topping out at 1.00 b/t where the coupled train does 2.00.

```java
@Inject(method = "getMaxSpeed", at = @At("HEAD"), cancellable = true)
private void gm$trainCap(ServerLevel level, CallbackInfoReturnable<Double> cir) {
    Train t = ((CoupledCart) this).gm$getTrain();
    if (t != null) cir.setReturnValue(t.cap);   // min over the consist of the HARDWARE caps,
                                                // ignoring the furnace 0.5x penalty
}
```

Hook **both** `AbstractMinecart.getMaxSpeed` and `NewMinecartBehavior.getMaxSpeed`.
`SIM_AUDIT.md` §0.3 establishes that the entity method is what `calculateTrackSpeed` and
`comeOffTrack` consult, while the behavior method feeds the client lerp-step weight — hook
only the entity one and long trains at 8 b/t will render with visibly wrong interpolation.

Also **disable vanilla's `push` field mechanic** while coupled. `MinecartFurnace.push` +
`applyNaturalSlowdown`'s `deltaMovement.multiply(0.8,0,0.8).add(push)` is a completely
separate propulsion model that will fight the train solver. While coupled, `push` should be
forced to `Vec3.ZERO` and the tractive-force model used instead. Uncoupled furnace carts
keep vanilla behaviour untouched.


### 5.6 Why tractive force, and not just more powered rail

`tools/SIM_AUDIT.md` (independent audit of the 26.2 movement code) establishes a fact that
turns the furnace-cart proposal from "a nice idea" into "the only way this works":

> `TrackIteration.hasBoosted` is **per tick**, not per iteration. A cart receives **at most
> one +0.06 boost per tick**, no matter how many powered rails it crosses.

The equilibrium is therefore closed-form, `v_terminal = 0.06 / (1 - slowdown)`:

| cart | slowdown | terminal speed on 100 % powered rail |
|---|---|---|
| empty minecart | 0.975 | **2.40 b/t** |
| full chest cart | 0.9555 | 1.35 b/t |
| empty chest cart | 0.9701 | 2.01 b/t |

Powered-rail **density is irrelevant** — every 1, 2 or 3 blocks all measure exactly 2.4000
b/t. So an 8.0 b/t high-speed rail is a *track* capability that vanilla propulsion simply
cannot reach.

For a *train* it is worse still, because the boost is mass-weighted (§4.4): a 10-cart
consist with one cart over a booster gets `0.06/10` of the impulse. A fully-boostered
10-cart loaded train tops out around 1.35 b/t.

The tractive-force model has no such ceiling: `v_top = n·F_ENGINE / R` with
`F_ENGINE = 0.37 × cap` gives a lone locomotive `v_top ≈ 9.9 × cap`, so it is *cap*-limited,
not propulsion-limited, and a loaded consist is limited by how many engines you bolt on.
**That is the whole design.** Powered rails become what they should be — a starter and a
top-up — and the furnace cart becomes the thing that actually moves freight.

It also resolves an open question from `DESIGN.md`: high-speed rail does not need to be a
3.4× booster. It needs to raise the *cap*; the engines supply the force.

---

## 6. Chest-train logistics

### 6.1 Stopping is the precondition

Loading and unloading only happen when the train's `|v| < 0.01` **and** the train is
`held` (see the Station block below). Doing it in motion would be a duplication and
race-condition surface for no gameplay benefit.

### 6.2 Hoppers and droppers — no new code needed

Vanilla hoppers already interact with `ContainerEntity` minecarts sitting on top of / below
them. Because a stopped train's carts are 1.20 blocks apart, a row of hoppers under the
track loads or unloads **the whole train in parallel** with zero special handling. That is a
genuinely nice emergent property and it should be the documented, recommended pattern:

```
 [C][C][C][C][C]      <- 5 chest carts, 1.20 blocks apart
 ===============      <- rail
 [H][H][H][H][H]      <- hoppers, one per cart
```

Hopper transfer is 1 item / 8 ticks each, so a 5-wagon train fills at 5 items / 8 ticks.
Long trains load proportionally faster, which is the correct incentive.

### 6.3 Station block

A dedicated block is where the interesting behaviour lives:

* **Hold / release.** Powered = hold (the train is force-braked and pinned, `v = 0`,
  traction cut). Unpowered = release. This is the redstone-legible interface.
* **Align.** On hold, the head cart is trimmed to sit exactly over the station block, so a
  hopper array lines up with the wagons deterministically. Implement it as a target
  arc-length offset fed into the same trim loop — no new mechanism.
* **Comparator output.** Emit the **train's average fill**, 0–15, so `station -> comparator
  -> dispatch` is a two-block redstone contract.
* **Manifest.** Right-click opens a read-only screen listing the consist: per cart its type,
  fill bar, and for engines their remaining fuel. This is the feature that makes a long
  train legible.

### 6.4 Combined inventory view

**Recommendation: expose a read-only aggregate, not a writable merged container.**

A writable `Container` spanning N carts would have to define slot ordering across a set that
can change between ticks (a cart is destroyed, uncoupled, or unloaded), and any external
automation holding a slot index would silently write into the wrong wagon. Instead:

* **Read-only aggregate** for the manifest screen and the comparator (cheap, always safe).
* **Explicit routing** for automation: the station's `insert(stack)` fills wagons
  front-to-back and `extract(filter)` drains back-to-front. Deterministic, order-stable, and
  it never exposes a slot index that can move.

If a writable merged view is wanted later, gate it behind the Station block so the train is
provably stopped and held for the whole transaction.

---

## 7. Edge cases

### 7.1 Chunk borders and unloaded chunks

A cart whose chunk unloads stops existing as far as the tick loop is concerned, while its
neighbour a block away may still be loaded and ticking. That is a **hard split**.

```
if (any cart in the train is not loaded)  ->  the whole train is INERT this tick:
        v := 0, no trim, no engine, no fuel burn.
```

Do **not** try to keep half a train moving. The alternative — the loaded half accelerating
away from the unloaded half — produces exactly the runaway `HARD_ERR` escalation the design
works so hard to avoid.

Detect with `level.hasChunkAt(cart.blockPosition())` plus an `isRemoved()` check, per cart,
during train assembly. Then:

* **The real fix is the chunk-loader tower** already on the `DESIGN.md` roadmap. A train
  moving at 8 blocks/tick outruns chunk loading; a coupled train that is 38 blocks long is
  *more* likely to straddle a loaded/unloaded boundary than a single cart. Coupling makes
  the chunk-loading corridor a hard requirement, not a nice-to-have.
* As a stopgap, config-cap `MAX_TRAIN_LENGTH` in worlds without the tower.

### 7.2 Entity tracking range

`EntityTypes` gives every minecart `.clientTrackingRange(8)` — 8 chunks, 128 blocks — with
the default `updateInterval` of 3 ticks. Consequences:

* A 38-block train is comfortably inside one tracking radius, so a player who can see the
  head can see the tail. Good.
* The **coupler-chain renderer must tolerate a missing partner**: at a tracking boundary the
  client may have cart A and not cart B. `level.getEntity(id) == null` → draw nothing. Never
  assume both ends exist.
* The client already interpolates through `NewMinecartBehavior.lerpSteps`, one entry per
  rail sub-step. Because coupled carts move through the same `moveAlongTrack` path, they
  produce the same lerp steps and the whole train interpolates smoothly for free. **This is
  the single strongest argument for keeping carts moving themselves rather than teleporting
  followers.**
* Consider raising the tracking range for coupled carts if long trains at 8 b/t show tail
  pop-in; measure before changing it, because it multiplies packet volume.

### 7.3 Server restart

Handled by the UUID persistence in §2.2. On load, `frontUuid`/`backUuid` resolve lazily —
`((ServerLevel) level).getEntity(uuid)` — the first time the train is assembled. If a
partner does not resolve after ~20 ticks *and* its chunk is loaded, the partner is genuinely
gone: clear the link and log at debug. Do not clear it while the chunk is unloaded.

`arcLength` is saved, so a train reloads with its internal geometry intact and there is no
startup transient.

### 7.4 Cross-dimension

**Disallowed.** Checked at couple time, and any coupled cart that would change dimension is
uncoupled first (§7.6). There is no sane meaning for a coupling whose two ends are in
different `ServerLevel`s: they tick independently, the arc lengths are unrelated, and the
solver would command nonsense.

### 7.5 A cart is destroyed

`AbstractMinecart` extends `VehicleEntity`; destruction runs through `destroy()` /
`remove(RemovalReason)`. Inject at `HEAD` of `remove`:

```
onCartRemoved(cart):
    uncouple(cart.front, cart)          // heal both links
    uncouple(cart, cart.back)
    // the train splits into two independent trains; both keep their momentum
```

The two halves keep their current speed and simply coast apart under normal physics. Do
**not** re-link them across the gap: a cart being blown up in the middle of a train should
visibly split the train. That is the readable outcome.

### 7.6 Nether portals

`AbstractMinecart.getRelativePortalPosition` is overridden in vanilla, so carts do travel
through portals. Uncouple the entire train the tick a coupled cart's `portalTime` starts, and
message the player. Trying to keep a train coupled across a portal means coupling across
dimensions (§7.4).

### 7.7 Collision with other trains, and vanilla's push logic

The good news, from the decompile: on the experimental path,
`NewMinecartBehavior.pushAndPickupEntities()` only calls `pushEntities()` when
`horizontalCollision || verticalCollision` — i.e. only when a cart is jammed against a
**block**. And `pickupEntities()` explicitly skips `AbstractMinecart`. So carts that merely
sit 1.20 blocks apart **do not push each other at all**, and the solver is not fighting
vanilla in normal operation. `[S10]`

Still, guard the two remaining paths:

```java
@Inject(method = "push(Lnet/minecraft/world/entity/Entity;)V", at = @At("HEAD"), cancellable = true)
private void gm$noPushWithinTrain(Entity other, CallbackInfo ci) {
    if (other instanceof CoupledCart o
            && ((CoupledCart) this).gm$getTrain() == o.gm$getTrain()
            && ((CoupledCart) this).gm$getTrain() != null) {
        ci.cancel();                       // never let a train shove itself
    }
}
```

`AbstractMinecart.pushOtherMinecart` also has a special case
`if (otherMinecart.isFurnace() && !this.isFurnace())` that multiplies velocities by 0.2/0.95
— exactly the sort of thing that would knife a coupled consist. The blanket cancel above
covers it.

**Train-vs-train.** Two *different* trains that collide should exchange momentum as rigid
bodies, not per-cart:

```
v_a' = v_b' = (M_a*v_a + M_b*v_b) / (M_a + M_b)      // perfectly inelastic
```

Detect it in `preTick` by testing whether the head/tail carts of two trains are within
`REST_LENGTH` and closing. Optionally auto-couple them if the config allows ("shunting"),
which is a genuinely fun feature and is free given the machinery already exists.

Until the signal-block system from `DESIGN.md` lands, rear-ending is the expected failure
mode of a busy line; making it an inelastic merge rather than an explosion of carts is the
minimum bar.

### 7.8 Curves, slopes and junctions at speed

* **Curves** are handled with no special code because the solver commands a *scalar* speed
  and takes each cart's *direction* from its own rail. `[S6]` runs a 10-cart train through a
  90°/90° chicane at 0.4, 2.0, 4.0 and 8.0 b/t: `maxErr = 0.0000` in every case; minimum
  chord 1.058 for a nominal 1.20.
* **Slopes** enter the *force sum*, not the constraint, so the couplings never notice a hill
  at all: `maxErr = 0.0000` across a 40-block 45° climb on every consist tested. `[S5]`
* **Junctions** are the one place where "each cart follows its own rail" is not
  automatically right: a **switch rail must not change state while a train occupies it**, or
  the tail of the train takes a different route from the head. Lock a switch for as long as
  any cart of a train is within `MAX_TRAIN_LENGTH * REST_LENGTH` of it and approaching.
  This is a Station/Switch-block responsibility, listed here so it is not forgotten.

### 7.9 Players riding

* `getSlowdownFactor()` returns 0.997 when a cart `isVehicle()`, so a ridden cart is
  *less* draggy. That is already in the mass-weighted `keep`.
* A passenger adds `MASS_RIDER = 0.75`.
* `NewMinecartBehavior.calculatePlayerInputSpeed` lets a `ServerPlayer` passenger steer.
  **Suppress it for coupled carts** (it is inside `calculateTrackSpeed`, so §4.2's
  passthrough already does this). Instead, route rider input to the *train*: a player in
  **any** cart of the train controls the whole train's throttle. That is a much better
  feature than per-cart steering anyway.
* Dismount uses `getDismountLocationForPassenger`; nothing to change.

### 7.10 The leader derails

`[S7]`: a 6-cart loaded train at 2.0 b/t runs off the end of the track. Once the head leaves
the rails, `comeOffTrack` takes over — it is ballistic, and its horizontal arc length stops
tracking anything meaningful.

**Two break triggers are needed, and it is the second one that actually fires:**

```
break the coupling if:
    |arcError| > BREAK_DIST                     (4.00 blocks)
 OR either end has left the rails
```

In the measured derailment all 5 couplings break on the *off-rails* trigger at tick 99; the
consist never reaches `BREAK_DIST` because it falls as a group. A design that only watches
the distance threshold would drag the whole train off the cliff still coupled.

On break: clear both links, play `BLOCK_CHAIN_BREAK`, and (config) drop a coupler item so
the failure is not free.

---

## 8. Engine limitations found in 26.2

These are the things that could block or degrade this design. All were found by reading the
decompile and confirmed in simulation.

### 8.1 `moveAlongTrack` has no iteration cap — this can hang the server

```java
while (trackIteration.shouldIterate() && this.minecart.isAlive()) { ... }
```

The loop runs **once per rail block the cart crosses in a tick**. There is no upper bound.
Hand it a diverged velocity and the server thread spins. Measured: with `K_TRIM = 1.0` and a
2-tick-stale measurement, one tick exceeded **10 000 iterations**. `[S2]`

**Mitigation (mandatory):** the absolute clamp `CMD_ABS_MAX_FRAC = 2.0 × cap` in §4.6. This
is a safety rail, not a tuning knob. Consider also a defensive mixin that caps the loop at
`~4 × cap` iterations and logs, so a future bug degrades into a stutter rather than a hang.

### 8.2 `MinecartFurnace.getMaxSpeed` returns `super × 0.5`

The locomotive is the slowest vehicle in its own train. Must be overridden — §5.5. This is
the single most likely thing to be missed in implementation, because everything *works*, it
just runs at half speed and nobody knows why.

### 8.3 `MinecartFurnace.push` is a second, incompatible propulsion model

`applyNaturalSlowdown` does `deltaMovement.multiply(0.8,0,0.8).add(this.push)`, a
completely different dynamics with its own terminal velocity. It must be zeroed while
coupled or it fights the solver every tick. §5.5.

### 8.4 `AbstractMinecart.pushOtherMinecart` has furnace-specific special cases

```java
if (otherMinecart.isFurnace() && !this.isFurnace()) {
    this.setDeltaMovement(movement.multiply(0.2, 1.0, 0.2));   // 80% of the speed, gone
    ...
}
```

Exactly the kind of thing that would knife a consist. Cancelled by the `push` mixin in §7.7.
The mitigating factor is that on the experimental path `pushEntities` only runs on block
collision, so this fires rarely — which makes it the sort of bug that only shows up in a
tunnel, three weeks after release.

### 8.5 Entity tick order is not train order

Discussed at length in §4.1. Not fatal, but it is the reason the solver must run from
`START_WORLD_TICK` rather than from `AbstractMinecart.tick`, and the reason `K_TRIM` is
0.35 rather than the mathematically optimal 1.0.

### 8.6 `calculateTrackSpeed` is private

Requires a name-targeted mixin `@Inject` (§4.2). Works, but it is the most
mapping-fragile part of the design. Fallback: `@Redirect` its single call site inside
`moveAlongTrack`.

### 8.7 Client-side interpolation is per-entity

`NewMinecartBehavior.lerpSteps` is a per-cart list; there is no notion of a train on the
client. Two consequences:
* the coupler chain must be drawn from **interpolated** positions
  (`getCartLerpPosition(partialTicks)`) of both ends, or it will visibly detach from the
  carts at high speed;
* server-side positional teleports of followers would appear as a rubber-band. Another
  reason the design commands velocities and never teleports.

### 8.8 Not a limitation, but worth knowing

`pushAndPickupEntities` only pushes on block collision, and `pickupEntities` explicitly
skips `AbstractMinecart`. The "carts push each other" behaviour the brief warned about is
therefore much weaker on the experimental path than on the classic one. Coupling at 1.20
blocks does not trip it at all. `[S10]`

---

## 9. Recommended constants

Every value below is the one the simulator was run with, and the tag is the scenario that
justifies it.

### 9.1 Solver

| Constant | Value | Evidence |
|---|---|---|
| `REST_LENGTH` | **1.20** blocks | `[S10]` min chord through a 90° corner is 1.058, clear of the 0.98 hitbox. At 1.00 it measures 0.918 and the carts intersect. 1.10 is the true floor; 1.20 is the floor plus margin for the trim's steady-state error. |
| `MAX_COUPLE_DIST` | **2.00** blocks | Reachable by hand, still unambiguous about which cart is meant. |
| `BREAK_DIST` | **4.00** blocks | Above every measured transient (worst observed: 1.9 during a derailment) and below anything a player would read as "still a train". |
| `MAX_TRAIN_LENGTH` | **32** carts | `[S8]` measures maxErr 0.44 at 10 carts and 0.48 at 32 — flat in N. The limit is chunk-loading (38 blocks of train), not the solver. |
| `K_TRIM` | **0.35** | `[S2]` step response. `GOOD` at both 1-tick and 2-tick measurement latency: recovers a 0.6-block yank in 7 and 6 ticks with 2 % and 6 % overshoot. K = 0.5 rings at 2-tick latency (25 % overshoot); K ≥ 1.0 diverges (88 blocks). K ≤ 0.2 is sluggish. |
| `V_TRIM_MAX_FRAC` | **0.25** × cap | Enough authority for normal noise, small enough that a solver bug cannot fling a cart. |
| `DEADBAND` | **0.01** blocks | Kills 1-tick jitter without letting real error accumulate. |
| `HARD_ERR` | **0.60** blocks (= ½ `REST_LENGTH`) | `[S8]` — without escalation a noise burst let carts overtake and the consist exploded to 47 blocks of error. |
| `CMD_ABS_MAX_FRAC` | **2.0** × cap | §8.1. Prevents a solver divergence from hanging the server thread. |
| `RIGID_3D_COUPLER` | **false** | `[S5]` — the 3-D-chord variant steps the target 0.35 blocks at every slope entry and trips `HARD_ERR` on every hill. |
| `BRAKE_KEEP` | **0.75** | `[S4]` — an 8-cart loaded train stops from 2.0 b/t in 10 ticks (1.504 -> 1.235 -> 0.930 -> 0.636 -> 0.436 -> 0.268 -> 0.165 -> 0.102 -> 0.063 -> 0.039 -> 0), with the consist length exactly 8.4000 throughout: zero telescoping. |
| `BRAKE_CUTS_TRACTION` | **true** | Otherwise the engines fight the brake and the train never fully stops. |

### 9.2 Mass and propulsion

| Constant | Value | Evidence |
|---|---|---|
| `MASS_EMPTY` | **1.00** | Unit. |
| `MASS_CARGO_FULL` | **2.00** | `[S3]` — with the vanilla container drag this makes a full wagon 3.6× an engine's resistance, which is what produces the 1-engine-per-2.5-wagons rule. |
| `MASS_FURNACE` | **0.50** | An engine is heavy but pulls its own weight many times over. |
| `MASS_RIDER` | **0.75** | Passengers are noticeable but not crippling; also offset by the 0.997 ridden drag. |
| `ENGINE_FORCE_PER_CAP` | **0.37** (× cap) | `[S3]` — tuned so 2 engines + 5 full wagons reach 99.7 % of cap and 1 engine reaches 52 %. |
| `FUEL_IDLE_PER_TICK` | **1.0** | Vanilla behaviour; makes idling cost. |
| `FUEL_WORK_COEF` | **2.0** | `[S11]` — ~1800 blocks/coal at 2.0 b/t, ~600 at 8.0 b/t. |

### 9.3 Config

Everything above belongs in `config/<modid>.json` under a `trains` object, alongside the
existing speed multipliers from `DESIGN.md` §4. The three that servers will actually want to
change are `MAX_TRAIN_LENGTH` (chunk-loading budget), `ENGINE_FORCE_PER_CAP` (difficulty)
and `FUEL_WORK_COEF` (economy).

---

## 10. Implementation order

1. `CoupledCart` duck interface + mixin fields + `ValueInput`/`ValueOutput` persistence.
2. `SynchedEntityData` int id + `TrainManager` assembly (walk, loop check, invariants).
3. `Coupler` item, `couple`/`uncouple`, all failure messages.
4. `START_WORLD_TICK` / `END_WORLD_TICK` hooks; arc-length accumulation; `forward` with
   hysteresis. **Verify against `tools/train_sim.py` before adding forces**: two coupled
   carts pushed by hand should hold 1.20 blocks exactly.
5. `calculateTrackSpeed` passthrough + the train-level force model (§4.4). Now a train moves.
6. `getMaxSpeed` override, `MinecartFurnace.push` suppression, `push` cancellation.
7. Tractive effort + fuel burn. Reproduce the `[S3]` table in-game.
8. Break triggers (`BREAK_DIST`, off-rails, removal, portal, chunk-unload inert).
9. Client: coupler chain renderer from interpolated positions of both ends.
10. Station block, manifest screen, comparator output, hold/release.
11. Switch-rail occupancy lock (§7.8).

Steps 1–5 are the load-bearing ones. Everything after step 8 is content.

---

## 11. Reproducing the numbers

```bash
cd tools
python3 train_sim.py           # all 14 scenarios, ~40 s
python3 train_sim.py --quick   # S1-S4 + S8 only
```

The constants live in `class C` at the top of `train_sim.py` and are the same names used in
this document. Change one and re-run to see which scenario complains.
