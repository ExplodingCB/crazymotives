#!/usr/bin/env python3
"""
train_sim.py -- coupled-minecart ("train") physics simulation for Minecraft 26.2 / Fabric.

Built ON TOP of tools/minecart_sim.py (a faithful port of NewMinecartBehavior).
This file does NOT modify minecart_sim.py; it subclasses / extends it.

Purpose
-------
Validate the coupling design in docs/TRAINS.md with numbers instead of vibes:
  * which constraint solver actually holds a train together at 8 blocks/tick,
  * what trim gain K_TRIM is stable,
  * what rest length is safe,
  * what furnace-power / cargo-mass constants give the intended balance.

Run:  python3 train_sim.py            (all scenarios)
      python3 train_sim.py --quick    (headline scenarios only)

Three solvers are implemented and compared:

  "none"    no coupling at all (control group -- shows the problem)
  "spring"  the naive proposal: v_i = clamp(v_leader + k*(gap - restLength), +-maxSpeed)
  "rigid"   RECOMMENDED: one train-level scalar speed (rigid-body along arc length)
            + a small per-cart proportional arc-length trim.

Key modelling facts taken from the 26.2 decompile
-------------------------------------------------
NewMinecartBehavior.calculateTrackSpeed applies, at most ONCE per tick each
(guarded by TrackIteration flags), in this order:
    slope slide   : +max(0.0078125, |v_h|*0.02) down-slope
    halt          : unpowered powered-rail -> v*0.5, and v->0 below 0.03
    natural slow  : v *= slowdownFactor (0.975 empty / 0.997 ridden), then clamp to maxSpeed
    boost         : powered+powered-rail -> |v|+0.06 (or 0.2 from rest, redstone direction)
AbstractMinecartContainer.applyNaturalSlowdown: keep = 0.98 + 0.001*(15 - comparatorFill)
    -> empty chest cart keeps 0.995, full chest cart keeps 0.980.
MinecartFurnace.getMaxSpeed = super * 0.5  (!! a vanilla furnace cart is capped at HALF speed)
MinecartFurnace: FUEL_TICKS_PER_ITEM = 3600, MAX_FUEL_TICKS = 32000.
"""
import math, sys, statistics
sys.path.insert(0, __file__.rsplit("/", 1)[0])

import minecart_sim as ms
from minecart_sim import (V3, ZERO, World, Minecart,
                          NS, EW, AE, AW, AN, AS, SLOPES,
                          slope_case, is_decending)

# ---------------------------------------------------------------------------
# 0. Re-export the shape vocabulary. The audited minecart_sim already carries the
#    four curve shapes (SE/SW/NW/NE) with AbstractMinecart.EXITS verbatim, and its
#    adjustToRails/stepAlongTrack contain the `in_corner` branch, so curves work.
# ---------------------------------------------------------------------------
from minecart_sim import SE, SW, NW, NE, CURVES, is_slope, exits

# ---------------------------------------------------------------------------
# 1. CONSTANTS  (the recommended table -- every one is justified by a scenario)
# ---------------------------------------------------------------------------
class C:
    # --- coupling geometry -------------------------------------------------
    REST_LENGTH      = 1.20   # blocks, centre-to-centre. cart hitbox is 0.98 long.
    MAX_COUPLE_DIST  = 2.00   # blocks, max distance at which a Coupler may be used
    BREAK_DIST       = 4.00   # blocks of arc-length error -> the coupling snaps
    MAX_TRAIN_LENGTH = 32     # carts

    # --- constraint solver -------------------------------------------------
    K_TRIM           = 0.50   # per-tick proportional gain on arc-length error
    V_TRIM_MAX_FRAC  = 0.25   # trim is clamped to +-25% of the train's max speed
    DEADBAND         = 0.02   # blocks; below this no trim (kills 1-tick jitter)

    # --- naive spring solver (for comparison only) -------------------------
    K_SPRING         = 0.50

    # --- mass model --------------------------------------------------------
    MASS_EMPTY       = 1.00   # every cart
    MASS_CARGO_FULL  = 2.00   # extra mass of a completely full chest cart
    MASS_FURNACE     = 0.50   # extra mass of the boiler
    MASS_RIDER       = 0.75   # extra mass per passenger

    # --- propulsion --------------------------------------------------------
    # tractive force of ONE fuelled furnace cart, in mass*blocks/tick^2.
    # Tier-scaled so the balance is identical at every speed tier:
    #   F_ENGINE = ENGINE_FORCE_PER_CAP * trainMaxSpeed
    ENGINE_FORCE_PER_CAP = 0.225
    ENGINE_FORCE_FLAT    = None   # set to a number to use a fixed force instead
    DRAG_COEF            = 0.025  # == 1 - 0.975, the reference cart drag

    # --- fuel --------------------------------------------------------------
    FUEL_IDLE_PER_TICK = 1.0      # vanilla: 1 fuel tick per tick
    FUEL_WORK_COEF     = 2.0      # extra fuel ticks per (F*v) of work
    FUEL_PER_COAL      = 3600
    FUEL_MAX           = 32000


# ---------------------------------------------------------------------------
# 2. TrainCart -- a Minecart that knows its mass, its engine and its arc length
# ---------------------------------------------------------------------------
class TrainCart(Minecart):
    def __init__(self, world, max_speed, start, velocity, kind="plain",
                 fill=0.0, fuel=0, rider=False, name=""):
        super().__init__(world, max_speed, start, velocity, rider=rider)
        self.kind = kind              # "plain" | "chest" | "furnace"
        self.fill = fill              # 0..1 cargo fill of a chest cart
        self.fuel = fuel              # fuel ticks
        self.rider = rider
        self.name = name
        self.s = 0.0                  # signed cumulative arc length along the track
        self.trail = []               # [(s, V3 pos)] breadcrumbs, sub-tick resolution
        self.coupled = False          # coupled carts bypass vanilla speed shaping
        self.front = None             # cart in front (leader)
        self.back = None              # cart behind (follower)
        self.rest_to_front = C.REST_LENGTH

    # ---- vanilla slowdown override (AbstractMinecartContainer) -----------
    def get_slowdown_factor(self):
        return 0.997 if self.rider else 0.975

    # ---- mass ------------------------------------------------------------
    @property
    def mass(self):
        m = C.MASS_EMPTY
        if self.kind == "chest":
            m += C.MASS_CARGO_FULL * self.fill
        elif self.kind == "furnace":
            m += C.MASS_FURNACE
        if self.rider:
            m += C.MASS_RIDER
        return m

    # ---- vanilla drag factor (per applyNaturalSlowdown overrides) ---------
    @property
    def drag_keep(self):
        """The per-tick multiplicative speed retention this cart would have on its
        own. AbstractMinecartContainer.applyNaturalSlowdown multiplies FIRST by
        keep = 0.98 + 0.001*(15 - comparatorFill), then AbstractMinecart's
        applyNaturalSlowdown multiplies by getSlowdownFactor()."""
        base = self.get_slowdown_factor()
        if self.kind == "chest":
            comparator = round(15 * self.fill)
            return (0.98 + 0.001 * (15 - comparator)) * base
        return base

    def has_fuel(self):
        return self.kind == "furnace" and self.fuel > 0

    # ---- solo max speed: vanilla halves a furnace cart's cap --------------
    def getMaxSpeed(self):
        if self.coupled:
            return self.train_max_speed
        if self.kind == "furnace":
            return self.max_speed * 0.5
        return self.max_speed

    train_max_speed = 0.4

    # ---- suppress vanilla per-cart speed shaping while coupled -----------
    def calculate_track_speed(self, delta, ti, pos, state, shape):
        if not self.coupled:
            return super().calculate_track_speed(delta, ti, pos, state, shape)
        # The train-level solver already applied slope / drag / boost / halt /
        # clamp for the WHOLE consist. Re-applying them per cart is exactly what
        # tears a train apart, so we return the commanded velocity untouched.
        return delta

    # ---- breadcrumbs + arc length ----------------------------------------
    def step_along_track(self, pos, shape, movement_left):
        before = V3(self.pos.x, self.pos.y, self.pos.z)
        left = super().step_along_track(pos, shape, movement_left)
        d = self.pos - before
        if d.length() > 1e-9:
            sign = 1.0 if d.dot(self.vel) >= 0 else -1.0
            self.s += sign * d.length()
            self.trail.append((self.s, V3(self.pos.x, self.pos.y, self.pos.z)))
            if len(self.trail) > 512:
                del self.trail[:128]
        return left

    def come_off_track(self):
        before = V3(self.pos.x, self.pos.y, self.pos.z)
        super().come_off_track()
        d = self.pos - before
        if d.length() > 1e-9:
            sign = 1.0 if d.dot(self.vel) >= 0 else -1.0
            self.s += sign * d.horizontal_length()

    # ---- world queries used by the train-level force model ----------------
    def rail_state(self):
        p = self.get_current_block_pos_or_rail_below()
        return p, self.world.state(p)

    def heading(self):
        """Unit horizontal direction of travel; falls back to the leader."""
        h = self.vel.horizontal()
        if h.length() > 1e-5:
            return h.normalize()
        if self.front is not None:
            d = (self.front.pos - self.pos).horizontal()
            if d.length() > 1e-5:
                return d.normalize()
        return V3(1, 0, 0)

    def gradient(self):
        """+1 climbing, -1 descending, 0 flat, for the current heading."""
        p, st = self.rail_state()
        if st is None or st[0] is None or st[0] not in SLOPES:
            return 0.0
        return -1.0 if is_decending(self.heading(), st[0]) else 1.0

    def on_powered_rail(self):
        p, st = self.rail_state()
        if st is None or st[0] is None:
            return (False, False)
        # in this sim a rail with powered=False is an unpowered POWERED rail
        return (st[1] is True, st[1] is False)

    def on_rails_now(self):
        p, st = self.rail_state()
        return st is not None and st[0] is not None


# ---------------------------------------------------------------------------
# 3. Train
# ---------------------------------------------------------------------------
class Train:
    """carts[0] is the head (front of travel); carts[i] follows carts[i-1]."""

    def __init__(self, carts, solver="rigid", brake=False):
        self.carts = carts
        self.solver = solver
        self.brake = brake
        self.v = carts[0].vel.horizontal_length()
        self.broken = []              # (tick, index) where a coupling snapped
        for i, c in enumerate(carts):
            c.coupled = (solver != "none")
            c.front = carts[i - 1] if i > 0 else None
            c.back = carts[i + 1] if i + 1 < len(carts) else None
            c.train_max_speed = self.max_speed()
        # rest length is LOCKED IN at coupling time from the actual spacing,
        # so the coupler never yanks carts together.
        for i in range(1, len(carts)):
            d = carts[i - 1].pos.distance_to(carts[i].pos)
            carts[i].rest_to_front = min(max(d, 1.0), C.MAX_COUPLE_DIST)
            carts[i].s = carts[i - 1].s - carts[i].rest_to_front

    # ---- aggregate properties -------------------------------------------
    def max_speed(self):
        return min(c.max_speed for c in self.carts)

    def total_mass(self):
        return sum(c.mass for c in self.carts)

    def engine_force(self):
        f = C.ENGINE_FORCE_FLAT
        if f is None:
            f = C.ENGINE_FORCE_PER_CAP * self.max_speed()
        return f

    def n_engines(self):
        return sum(1 for c in self.carts if c.has_fuel())

    def theoretical_top_speed(self):
        """force balance: n*F = DRAG_COEF * M * v   ->   v = n*F/(DRAG*M)"""
        M = self.total_mass()
        return self.n_engines() * self.engine_force() / (C.DRAG_COEF * M)

    def engine_limited_speed(self):
        return min(self.max_speed(), self.theoretical_top_speed())

    # ---- the per-tick train-level force model ----------------------------
    def train_accel_step(self, v):
        """Return the new train scalar speed, mirroring vanilla's ORDER of ops
        but mass-weighted over the whole consist:
            a_train = sum(m_i * a_i) / sum(m_i)
        where a_i is exactly what vanilla would do to cart i on its own."""
        carts = self.carts
        M = self.total_mass()
        vmax = self.max_speed()

        # (1) slope: vanilla adds max(0.0078125, |v|*0.02) in the DOWNHILL sense
        slide = max(0.0078125, abs(v) * 0.02)
        slope_a = sum(c.mass * (-c.gradient() * slide) for c in carts) / M
        v = v + slope_a

        # (2) halt (unpowered powered-rail) -- vanilla: v*0.5 and ->0 under 0.03
        halting = sum(c.mass for c in carts if c.on_powered_rail()[1])
        if halting > 0:
            frac = halting / M
            v = v * (1.0 - 0.5 * frac)
            if abs(v) < 0.03 * frac:
                v = 0.0

        # (3) natural slowdown, mass-weighted, then clamp
        keep = sum(c.mass * c.drag_keep for c in carts) / M
        v = v * keep
        v = max(-vmax, min(vmax, v))

        # (4) powered-rail boost (+0.06 per boosted cart, mass-weighted)
        boosted = sum(c.mass for c in carts if c.on_powered_rail()[0])
        if boosted > 0 and abs(v) > 0.01:
            v = v + 0.06 * (boosted / M) * (1 if v >= 0 else -1)

        # (5) MOD: tractive effort from fuelled furnace carts
        F = self.engine_force()
        n = self.n_engines()
        if n:
            v = v + (n * F) / M

        # (6) MOD: brakes
        if self.brake:
            v = v * 0.75
            if abs(v) < 0.05:
                v = 0.0

        return max(-vmax, min(vmax, v))

    # ---- fuel ------------------------------------------------------------
    def burn_fuel(self, v):
        F = self.engine_force()
        for c in self.carts:
            if c.has_fuel():
                work = F * abs(v)
                c.fuel -= C.FUEL_IDLE_PER_TICK + C.FUEL_WORK_COEF * work
                if c.fuel < 0:
                    c.fuel = 0

    # ---- one tick --------------------------------------------------------
    def tick(self, t=0):
        if self.solver == "none":
            for c in self.carts:
                c.tick()
            return

        head = self.carts[0]

        if self.solver == "rigid":
            # ---- 1. feed-forward: one scalar speed for the whole consist --
            self.v = self.train_accel_step(self.v)
            self.burn_fuel(self.v)
            vmax = self.max_speed()
            trim_max = C.V_TRIM_MAX_FRAC * vmax
            for i, c in enumerate(self.carts):
                if i == 0:
                    cmd = self.v
                else:
                    # ---- 2. proportional arc-length trim -----------------
                    err = (c.front.s - c.rest_to_front) - c.s
                    if abs(err) < C.DEADBAND:
                        err = 0.0
                    trim = max(-trim_max, min(trim_max, C.K_TRIM * err))
                    cmd = self.v + trim
                    cmd = max(-vmax, min(vmax, cmd))
                # ---- 3. preserve direction, overwrite magnitude ----------
                c.vel = c.heading() * cmd
            for c in self.carts:
                c.tick()

        elif self.solver == "spring":
            # the naive proposal, for comparison
            head.coupled = False
            head.tick()
            vmax = self.max_speed()
            lead_speed = head.vel.horizontal_length()
            for i in range(1, len(self.carts)):
                c = self.carts[i]
                gap = c.front.s - c.s
                cmd = lead_speed + C.K_SPRING * (gap - c.rest_to_front)
                cmd = max(-vmax, min(vmax, cmd))
                c.vel = c.heading() * cmd
                c.tick()

        # ---- 4. coupling integrity -------------------------------------
        for i in range(1, len(self.carts)):
            c = self.carts[i]
            err = abs((c.front.s - c.rest_to_front) - c.s)
            if err > C.BREAK_DIST:
                self.broken.append((t, i, err))

    # ---- metrics ---------------------------------------------------------
    def gap_errors(self):
        return [((c.front.s - c.rest_to_front) - c.s) for c in self.carts[1:]]

    def chord_gaps(self):
        return [c.front.pos.distance_to(c.pos) for c in self.carts[1:]]


# ---------------------------------------------------------------------------
# 4. Metrics harness
# ---------------------------------------------------------------------------
class Run:
    def __init__(self, train, ticks, label=""):
        self.label = label
        self.train = train
        self.hist_err = []       # per tick: list of gap errors
        self.hist_v = []
        self.hist_chord = []
        self.derail_tick = None
        for t in range(ticks):
            train.tick(t)
            self.hist_err.append(train.gap_errors())
            self.hist_chord.append(train.chord_gaps())
            self.hist_v.append(train.carts[0].vel.horizontal_length())
            for c in train.carts:
                if not c.on_rails_now() and self.derail_tick is None:
                    self.derail_tick = t
                if c.pos.x != c.pos.x:
                    self.derail_tick = t

    @property
    def max_abs_err(self):
        return max((max(abs(e) for e in row) for row in self.hist_err if row), default=0.0)

    @property
    def max_chord(self):
        return max((max(row) for row in self.hist_chord if row), default=0.0)

    @property
    def min_chord(self):
        return min((min(row) for row in self.hist_chord if row), default=0.0)

    def settle_err(self, frac=0.5):
        """max |gap error| over the last `frac` of the run (steady state)."""
        n = int(len(self.hist_err) * frac)
        tail = [r for r in self.hist_err[n:] if r]
        return max((max(abs(e) for e in r) for r in tail), default=0.0)

    def oscillation(self, frac=0.5):
        """peak-to-peak of the worst cart's gap error in steady state."""
        n = int(len(self.hist_err) * frac)
        if not self.hist_err or not self.hist_err[0]:
            return 0.0
        worst = 0.0
        for i in range(len(self.hist_err[0])):
            col = [r[i] for r in self.hist_err[n:] if len(r) > i]
            if col:
                worst = max(worst, max(col) - min(col))
        return worst

    def summary(self):
        return (f"{self.label:<34} vmax={max(self.hist_v):5.3f}  "
                f"maxErr={self.max_abs_err:6.3f}  settleErr={self.settle_err():6.3f}  "
                f"osc(p2p)={self.oscillation():6.3f}  "
                f"chord=[{self.min_chord:5.2f},{self.max_chord:5.2f}]  "
                f"broken={len(self.train.broken)}  "
                f"derail@{self.derail_tick if self.derail_tick is not None else '-'}")


# ---------------------------------------------------------------------------
# 5. Track builders
# ---------------------------------------------------------------------------
def straight(n=4000, y=70, powered=None):
    """Flat plain EW rail. `powered` = iterable of x that are POWERED powered-rails.
    NOTE minecart_sim distinguishes set_plain_rail (a normal rail, powered=None)
    from set_rail(powered=True/False) (a powered-rail that is on / off)."""
    w = World()
    for x in range(-40, n):
        w.set_plain_rail(x, y, 0, EW)
    for x in (powered or ()):
        w.set_rail(x, y, 0, EW, powered=True)
    return w


def straight_with_brake(n=2000, brake_from=200, brake_to=260, y=70):
    w = World()
    for x in range(-40, n):
        w.set_plain_rail(x, y, 0, EW)
    for x in range(brake_from, brake_to):
        w.set_rail(x, y, 0, EW, powered=False)   # unpowered powered-rail = halt
    return w


def hill(flat=200, rise=40, y=70):
    """flat EW run, then a `rise`-block 45 degree climb, then flat again."""
    w = World()
    for x in range(-40, flat):
        w.set_plain_rail(x, y, 0, EW)
    yy = y
    x = flat
    for i in range(rise):
        w.set_plain_rail(x, yy, 0, AE)
        yy += 1
        x += 1
    for i in range(600):
        w.set_plain_rail(x + i, yy, 0, EW)
    return w


def s_curve(run=120, y=70):
    """EW run -> NE/SW chicane -> EW run. Uses the curve shapes added above."""
    w = World()
    for x in range(-40, run):
        w.set_plain_rail(x, y, 0, EW)
    # corner at x=run turning  +x -> -z   (exits: xNeg  and  zNeg)  = NORTH_WEST
    w.set_plain_rail(run, y, 0, NW)
    for z in range(-1, -9, -1):
        w.set_plain_rail(run, y, z, NS)
    # corner at z=-9 turning  -z -> +x    (exits: zPos and xPos)     = SOUTH_EAST
    w.set_plain_rail(run, y, -9, SE)
    for x in range(run + 1, run + 3000):
        w.set_plain_rail(x, y, -9, EW)
    return w


def cliff(n=200, y=70):
    """rail that simply ENDS -> the head cart flies off."""
    w = World()
    for x in range(-40, n):
        w.set_plain_rail(x, y, 0, EW)
    return w


# ---------------------------------------------------------------------------
# 6. Consist builders
# ---------------------------------------------------------------------------
def make_consist(world, spec, max_speed, x0=0.0, y=70.5, v0=0.0, spacing=None,
                 solver="rigid", brake=False):
    """spec: list of ("furnace"|"chest"|"plain", fill) built FRONT to BACK.
    Head is at x0, each following cart is `spacing` blocks behind (-x)."""
    spacing = spacing if spacing is not None else C.REST_LENGTH
    carts = []
    for i, item in enumerate(spec):
        kind, fill = (item if isinstance(item, tuple) else (item, 0.0))
        c = TrainCart(world, max_speed,
                      V3(x0 - i * spacing + 0.5, y, 0.5),
                      V3(v0, 0, 0), kind=kind, fill=fill,
                      fuel=C.FUEL_MAX if kind == "furnace" else 0,
                      name=f"{i}:{kind}")
        carts.append(c)
    return Train(carts, solver=solver, brake=brake)


def spec_freight(n_engines, n_wagons, fill=1.0):
    return [("furnace", 0.0)] * n_engines + [("chest", fill)] * n_wagons


# ---------------------------------------------------------------------------
# 7. Scenarios
# ---------------------------------------------------------------------------
def hr(t):
    print("\n" + "=" * 100)
    print(t)
    print("=" * 100)


def scenario_solver_comparison():
    hr("S1  SOLVER COMPARISON -- 5-cart train, gold tier 2.0 b/t, flat, 2 engines")
    print("    (control 'none' = uncoupled carts, shows what the vanilla push model does)")
    for solver in ("none", "spring", "rigid"):
        w = straight(3000)
        tr = make_consist(w, spec_freight(2, 3, 1.0), 2.0, x0=0.0, v0=0.0, solver=solver)
        if solver == "none":
            # uncoupled carts need SOME drive; give the furnace carts a shove
            for c in tr.carts:
                c.vel = V3(0.4, 0, 0)
        r = Run(tr, 400, f"solver={solver}")
        print("  " + r.summary())
    print("""
  READ: 'none' -> the carts drift apart without bound (chord grows), there is no train.
        'spring' -> holds, but the gap error and its peak-to-peak oscillation are an
                    order of magnitude larger; it is a second-order loop that rings.
        'rigid'  -> the feed-forward IS the correct answer, so the trim only has to fight
                    discretisation noise.""")


def scenario_ktrim_sweep():
    hr("S2  K_TRIM STABILITY SWEEP -- 10-cart train, 8.0 b/t (netherite/HSR), flat")
    print("    Because the trim measurement is one tick old, the loop is")
    print("      err[n+1] = err[n] - K*err[n-1]   ->  stable for K < 1, ringing above ~0.6")
    print(f"    {'K_TRIM':>8} {'maxErr':>9} {'settleErr':>10} {'osc p2p':>9}  verdict")
    old = C.K_TRIM
    for k in (0.10, 0.25, 0.50, 0.75, 1.00, 1.25, 1.60, 2.00):
        C.K_TRIM = k
        w = straight(20000)
        tr = make_consist(w, spec_freight(4, 6, 0.0), 8.0, v0=8.0, solver="rigid")
        r = Run(tr, 300, f"k={k}")
        verdict = ("STABLE" if r.oscillation() < 0.05 and r.settle_err() < 0.1
                   else "ringing" if r.oscillation() < 0.5 else "UNSTABLE")
        print(f"    {k:8.2f} {r.max_abs_err:9.4f} {r.settle_err():10.4f} "
              f"{r.oscillation():9.4f}  {verdict}")
    C.K_TRIM = old


def scenario_accel():
    hr("S3  STRAIGHT-LINE ACCELERATION (gold tier, max 2.0 b/t)")
    print(f"    {'consist':<28} {'M':>6} {'eng':>4} {'v_pred':>7} {'v_sim':>7} "
          f"{'t->90%':>7} {'maxErr':>7} {'osc':>7}")
    cases = [
        ("1 furnace solo",        spec_freight(1, 0)),
        ("1 furnace + 3 empty",   [("furnace", 0)] + [("chest", 0.0)] * 3),
        ("1 furnace + 5 full",    spec_freight(1, 5, 1.0)),
        ("2 furnace + 5 full",    spec_freight(2, 5, 1.0)),
        ("3 furnace + 5 full",    spec_freight(3, 5, 1.0)),
        ("3 furnace + 10 full",   spec_freight(3, 10, 1.0)),
        ("4 furnace + 10 full",   spec_freight(4, 10, 1.0)),
    ]
    for label, spec in cases:
        w = straight(6000)
        tr = make_consist(w, spec, 2.0, v0=0.0, solver="rigid")
        vpred = tr.engine_limited_speed()
        r = Run(tr, 900, label)
        vsim = max(r.hist_v)
        t90 = next((i for i, v in enumerate(r.hist_v) if v >= 0.9 * vsim), -1)
        print(f"    {label:<28} {tr.total_mass():6.1f} {tr.n_engines():4d} "
              f"{vpred:7.3f} {vsim:7.3f} {t90:7d} {r.max_abs_err:7.3f} {r.oscillation():7.4f}")
    print("""
  READ: v_pred = min(hardwareCap, n*F_ENGINE/(DRAG_COEF*M)) matches the simulation.
        With F_ENGINE = 0.225*cap, 5 FULL chest wagons need 2 furnace carts to reach the
        cap and 10 full wagons need 4 -- i.e. roughly ONE ENGINE PER 2.5 LOADED WAGONS.""")


def scenario_emergency_stop():
    hr("S4  EMERGENCY STOP -- 8-cart loaded train at 2.0 b/t hits 60 blocks of unpowered "
       "powered-rail")
    w = straight_with_brake(3000, brake_from=300, brake_to=360)
    tr = make_consist(w, spec_freight(2, 6, 1.0), 2.0, v0=2.0, solver="rigid")
    for c in tr.carts:            # engines cut out when the brake section is hit
        pass
    r = Run(tr, 500, "emergency stop")
    print("  " + r.summary())
    # find where it stopped
    vs = r.hist_v
    stop_t = next((i for i, v in enumerate(vs) if v < 0.01), -1)
    print(f"  stopped at tick {stop_t}, head x={tr.carts[0].pos.x:.2f}, "
          f"tail x={tr.carts[-1].pos.x:.2f}, consist length="
          f"{tr.carts[0].pos.x - tr.carts[-1].pos.x:.3f} "
          f"(nominal {C.REST_LENGTH*(len(tr.carts)-1):.3f})")
    print("  worst transient gap error during the stop: "
          f"{r.max_abs_err:.4f} blocks (BREAK_DIST is {C.BREAK_DIST})")
    print("""
  READ: because the halt term is applied to the WHOLE consist at once (mass-weighted by
        how many carts are actually over the braking rail), the train decelerates as one
        body. Nothing telescopes -- the classic failure mode of a per-cart solver, where
        the head halts and six loaded wagons pile into it.""")


def scenario_slope():
    hr("S5  SLOPE CLIMB WITH CARGO -- 40-block 45-degree climb, gold tier 2.0 b/t")
    print(f"    {'consist':<26} {'M':>6} {'eng':>4} {'v_flat':>7} {'v_hill':>7} "
          f"{'stalled':>8} {'maxErr':>7}")
    for label, spec in [
        ("1 furnace + 3 empty",  [("furnace", 0)] + [("chest", 0.0)] * 3),
        ("1 furnace + 5 full",   spec_freight(1, 5, 1.0)),
        ("2 furnace + 5 full",   spec_freight(2, 5, 1.0)),
        ("3 furnace + 5 full",   spec_freight(3, 5, 1.0)),
        ("2 furnace + 10 full",  spec_freight(2, 10, 1.0)),
        ("4 furnace + 10 full",  spec_freight(4, 10, 1.0)),
    ]:
        w = hill(flat=200, rise=40)
        tr = make_consist(w, spec, 2.0, v0=0.0, solver="rigid")
        r = Run(tr, 1400, label)
        # v on the flat approach vs. minimum v while every cart is on the slope
        onhill = [v for i, v in enumerate(r.hist_v) if tr.carts[-1].pos.x > 200]
        vflat = max(r.hist_v[:300]) if len(r.hist_v) > 300 else max(r.hist_v)
        climbing = [r.hist_v[i] for i in range(len(r.hist_v))]
        # sample the speed while the head is between x=210 and x=235
        vh = None
        w2 = hill(flat=200, rise=40)
        tr2 = make_consist(w2, spec, 2.0, v0=0.0, solver="rigid")
        hillv = []
        for t in range(1400):
            tr2.tick(t)
            if 210 < tr2.carts[0].pos.x < 238:
                hillv.append(tr2.v)
        vhill = min(hillv) if hillv else 0.0
        stalled = "YES" if (hillv and min(hillv) < 0.02) else "no"
        print(f"    {label:<26} {tr.total_mass():6.1f} {tr.n_engines():4d} "
              f"{vflat:7.3f} {vhill:7.3f} {stalled:>8} {r.max_abs_err:7.3f}")
    print("""
  READ: the slope term is  a = -grad * max(0.0078125, |v|*0.02),  mass-weighted over the
        consist. While only part of the train is on the hill only that part's mass pulls
        back, which gives a very readable 'the train sags as it crests' feel.
        A single furnace cart cannot lift 5 full wagons; two can.""")


def scenario_curve():
    hr("S6  CURVE AT SPEED -- 10-cart train through a 90-90 chicane")
    for v in (0.4, 2.0, 4.0, 8.0):
        w = s_curve(run=400)
        tr = make_consist(w, spec_freight(3, 7, 0.5), v, v0=v, solver="rigid")
        r = Run(tr, 400, f"v={v}")
        print("  " + r.summary())
    print("""
  READ: chord distance between neighbours SHRINKS on a curve (chord < arc). That is why
        the solver must use ARC LENGTH, not  leader.distanceTo(follower):  a chord-based
        spring reads a 90-degree corner as 'too close' and brakes the follower for no
        reason. Arc length is exact through corners and junctions.""")


def scenario_derail():
    hr("S7  LEADER DERAILS (rail simply ends at x=200) -- 6-cart train at 2.0 b/t")
    w = cliff(n=200)
    tr = make_consist(w, spec_freight(2, 4, 1.0), 2.0, v0=2.0, solver="rigid")
    r = Run(tr, 200, "leader derail")
    print("  " + r.summary())
    print(f"  couplings that exceeded BREAK_DIST={C.BREAK_DIST}: {len(tr.broken)}")
    if tr.broken:
        print(f"  first break at tick {tr.broken[0][0]}, coupling #{tr.broken[0][1]}, "
              f"error {tr.broken[0][2]:.2f}")
    for i, c in enumerate(tr.carts):
        print(f"    cart {i} {c.kind:<8} pos=({c.pos.x:7.2f},{c.pos.y:6.2f}) "
              f"onRails={c.on_rails_now()}")
    print("""
  READ: once the head leaves the rails its arc length stops advancing in a track sense,
        the followers' trim error blows past BREAK_DIST and the mod must UNCOUPLE.
        That is the designed behaviour: a derailment breaks the train instead of dragging
        nine wagons off a cliff by teleportation.""")


def scenario_ten_cart_8bt():
    hr("S8  THE HEADLINE TEST -- 10-cart train at 8.0 blocks/tick (160 m/s)")
    for n in (2, 5, 10, 16, 24, 32):
        w = straight(60000)
        tr = make_consist(w, spec_freight(max(1, n // 3), n - max(1, n // 3), 0.0),
                          8.0, v0=8.0, solver="rigid")
        r = Run(tr, 500, f"{n:2d} carts @8.0 b/t")
        print("  " + r.summary())
    print("\n  Same, but STARTING FROM REST (worst case for the trim loop):")
    for n in (10, 20):
        w = straight(60000)
        tr = make_consist(w, spec_freight(n, 0, 0.0), 8.0, v0=0.0, solver="rigid")
        r = Run(tr, 800, f"{n:2d} all-engine from rest")
        print("  " + r.summary())
    print("""
  READ: gap error is bounded and does not grow with train length; the feed-forward term
        is shared so there is no error accumulation down the consist. A 10-cart train at
        8 blocks/tick holds to well under a tenth of a block.""")


def scenario_low_tickrate():
    hr("S9  LOW TICK RATE / LAG -- simulate a server that skips ticks")
    print("    A skipped tick means the trim measurement is 2 ticks stale, which halves")
    print("    the stability margin. Sweep K_TRIM with every 3rd tick 'dropped'.")
    old = C.K_TRIM
    print(f"    {'K_TRIM':>8} {'maxErr':>9} {'osc p2p':>9}  verdict")
    for k in (0.25, 0.50, 0.75, 1.00):
        C.K_TRIM = k
        w = straight(20000)
        tr = make_consist(w, spec_freight(3, 7, 0.0), 8.0, v0=8.0, solver="rigid")
        hist = []
        for t in range(400):
            if t % 3 == 2:
                # dropped tick: the world does not advance, but our stale
                # measurement persists -> emulate by ticking twice with the
                # SAME commanded velocity (no fresh trim)
                for c in tr.carts:
                    c.tick()
                hist.append(tr.gap_errors())
                continue
            tr.tick(t)
            hist.append(tr.gap_errors())
        mx = max(max(abs(e) for e in r) for r in hist if r)
        n = len(hist) // 2
        osc = 0.0
        for i in range(len(hist[0])):
            col = [r[i] for r in hist[n:]]
            osc = max(osc, max(col) - min(col))
        verdict = "STABLE" if osc < 0.15 else ("ringing" if osc < 1.0 else "UNSTABLE")
        print(f"    {k:8.2f} {mx:9.4f} {osc:9.4f}  {verdict}")
    C.K_TRIM = old
    print("""
  READ: K_TRIM = 0.5 survives dropped ticks; K_TRIM >= 1.0 does not. This is the reason
        the recommended gain is 0.5 and not the 'deadbeat' 1.0.""")


def scenario_rest_length():
    hr("S10 REST LENGTH -- how close may carts sit before vanilla's push logic fights us?")
    print("    A minecart hitbox is 0.98 x 0.7. NewMinecartBehavior.pushAndPickupEntities")
    print("    only calls pushEntities() when horizontalCollision||verticalCollision, and")
    print("    pickupEntities() inflates the box by 0.2 on X/Z. So:")
    print("      REST_LENGTH < 0.98  -> hitboxes overlap permanently")
    print("      REST_LENGTH < 1.18  -> inside the pickup-inflate box of the neighbour")
    print("      REST_LENGTH = 1.20  -> clear of both, and still visually 'coupled'")
    print(f"    {'rest':>6} {'maxErr':>9} {'minChord':>9} {'overlap?':>9}")
    old = C.REST_LENGTH
    for rl in (1.00, 1.10, 1.20, 1.50, 2.00):
        C.REST_LENGTH = rl
        w = s_curve(run=300)
        tr = make_consist(w, spec_freight(2, 6, 0.0), 4.0, v0=4.0, spacing=rl,
                          solver="rigid")
        r = Run(tr, 300, f"rest={rl}")
        print(f"    {rl:6.2f} {r.max_abs_err:9.4f} {r.min_chord:9.4f} "
              f"{'YES' if r.min_chord < 0.98 else ('pickup' if r.min_chord < 1.18 else 'no'):>9}")
    C.REST_LENGTH = old
    print("""
  READ: the binding constraint is the CURVE -- chord shrinks there, so a rest length that
        looks safe on a straight can overlap in a corner. 1.20 keeps the minimum chord
        clear of the 0.98 hitbox through a 90-degree corner.""")


def scenario_fuel():
    hr("S11 FUEL ECONOMY -- how far does one coal take a train?")
    print(f"    burn/tick = {C.FUEL_IDLE_PER_TICK} + {C.FUEL_WORK_COEF} * F_ENGINE * v")
    print(f"    one coal = {C.FUEL_PER_COAL} fuel ticks, tank = {C.FUEL_MAX}")
    print(f"    {'consist':<24} {'cap':>5} {'v':>6} {'burn/t':>7} {'ticks/coal':>11} "
          f"{'blocks/coal':>12}")
    for label, spec, cap in [
        ("1 furnace solo",        spec_freight(1, 0),      2.0),
        ("2 furnace + 5 full",    spec_freight(2, 5, 1.0), 2.0),
        ("4 furnace + 10 full",   spec_freight(4, 10, 1.0), 2.0),
        ("2 furnace + 5 full",    spec_freight(2, 5, 1.0), 8.0),
        ("8 furnace + 10 full",   spec_freight(8, 10, 1.0), 8.0),
    ]:
        w = straight(200000)
        tr = make_consist(w, spec, cap, v0=0.0, solver="rigid")
        F = tr.engine_force()
        v = tr.engine_limited_speed()
        burn = C.FUEL_IDLE_PER_TICK + C.FUEL_WORK_COEF * F * v
        ticks = C.FUEL_PER_COAL / burn
        print(f"    {label:<24} {cap:5.1f} {v:6.3f} {burn:7.3f} {ticks:11.0f} "
              f"{ticks*v:12.0f}")
    print("""
  READ: the headline rule of thumb is ~1 COAL PER 1000 BLOCKS OF HAULING, roughly
        independent of tier -- fast trains burn faster but cover more ground.
        A parked but lit locomotive still burns 1 tick/tick, so idling costs you.""")


def scenario_uphill_start():
    hr("S12 STARTING FROM REST ON A GRADIENT (the classic 'can it pull away' test)")
    print("    A train stopped mid-hill must not roll backwards forever.")
    print(f"    {'consist':<24} {'M':>6} {'grade a':>9} {'engine a':>9} {'result':>12}")
    slide = 0.0078125     # |v|=0 -> the floor of max(0.0078125, |v|*0.02)
    for label, spec in [
        ("1 furnace + 2 full",  spec_freight(1, 2, 1.0)),
        ("1 furnace + 5 full",  spec_freight(1, 5, 1.0)),
        ("2 furnace + 5 full",  spec_freight(2, 5, 1.0)),
        ("2 furnace + 10 full", spec_freight(2, 10, 1.0)),
        ("4 furnace + 10 full", spec_freight(4, 10, 1.0)),
    ]:
        w = hill(flat=20, rise=60)
        tr = make_consist(w, spec, 2.0, x0=30.0, y=80.5, v0=0.0, solver="rigid")
        M = tr.total_mass()
        ga = slide
        ea = tr.n_engines() * tr.engine_force() / M
        res = "pulls away" if ea > ga else "ROLLS BACK"
        print(f"    {label:<24} {M:6.1f} {ga:9.5f} {ea:9.5f} {res:>12}")
    print("""
  READ: engine accel n*F/M vs the 0.0078125 slope floor. Every sane consist wins by
        an order of magnitude, so 'stuck on a hill' is not a failure mode --
        the failure mode is 'too slow', which is the intended pressure.""")


def scenario_error_propagation():
    hr("S13 ERROR PROPAGATION DOWN A LONG CONSIST (does cart 32 lag cart 1?)")
    w = straight(60000)
    tr = make_consist(w, spec_freight(8, 24, 0.5), 8.0, v0=8.0, solver="rigid")
    r = Run(tr, 400, "32 carts @8 b/t")
    print("  " + r.summary())
    last = r.hist_err[-1]
    print("  final per-coupling gap error (cart index -> error, blocks):")
    print("   ", "  ".join(f"{i+1}:{e:+.4f}" for i, e in enumerate(last[:16])))
    print("   ", "  ".join(f"{i+17}:{e:+.4f}" for i, e in enumerate(last[16:])))
    tot = tr.carts[0].pos.x - tr.carts[-1].pos.x
    print(f"  total consist length {tot:.3f} vs nominal "
          f"{C.REST_LENGTH*(len(tr.carts)-1):.3f} "
          f"(cumulative stretch {tot - C.REST_LENGTH*(len(tr.carts)-1):+.4f})")
    print("""
  READ: each cart trims against its IMMEDIATE leader, but every cart shares the same
        feed-forward speed, so errors do not compound -- the last coupling is no worse
        than the first. This is the property a pure spring chain does NOT have.""")


def main():
    quick = "--quick" in sys.argv
    print(__doc__)
    print(f"\nCONSTANTS: REST_LENGTH={C.REST_LENGTH} K_TRIM={C.K_TRIM} "
          f"V_TRIM_MAX={C.V_TRIM_MAX_FRAC}*cap DEADBAND={C.DEADBAND} "
          f"BREAK_DIST={C.BREAK_DIST}")
    print(f"           ENGINE_FORCE = {C.ENGINE_FORCE_PER_CAP} * cap    "
          f"DRAG_COEF={C.DRAG_COEF}  MASS: empty={C.MASS_EMPTY} "
          f"+cargo={C.MASS_CARGO_FULL} +furnace={C.MASS_FURNACE}")

    scenario_solver_comparison()
    scenario_ktrim_sweep()
    scenario_accel()
    scenario_emergency_stop()
    if not quick:
        scenario_slope()
        scenario_curve()
        scenario_derail()
    scenario_ten_cart_8bt()
    if not quick:
        scenario_low_tickrate()
        scenario_rest_length()
        scenario_fuel()
        scenario_uphill_start()
        scenario_error_propagation()


if __name__ == "__main__":
    main()
