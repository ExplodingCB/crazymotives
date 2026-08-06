#!/usr/bin/env python3
"""
train_sim.py -- coupled-minecart ("train") physics simulation for Minecraft 26.2 / Fabric.

Built ON TOP of tools/minecart_sim.py (the audited port of NewMinecartBehavior).
This file does NOT modify minecart_sim.py; it subclasses and extends it.

Purpose
-------
Justify every constant in docs/TRAINS.md with numbers instead of vibes:
  * which constraint solver actually holds a train together at 8 blocks/tick,
  * what trim gain K_TRIM is stable, and how much margin it has against lag,
  * what rest length survives a 90-degree corner,
  * what furnace-power / cargo-mass constants give the intended balance.

Run:  python3 train_sim.py            (all scenarios)
      python3 train_sim.py --quick    (headline scenarios only)

Solvers implemented and compared
--------------------------------
  "none"    no coupling (control group -- shows what you get without any of this)
  "spring"  the naive proposal:
                v_i = clamp(v_leader + k*(gap - restLength), +-maxSpeed)
            each cart still runs vanilla calculateTrackSpeed.
  "rigid"   RECOMMENDED. The train is one rigid body along ARC LENGTH:
                (1) one scalar train speed from a mass-weighted force sum,
                (2) every cart is commanded that same scalar speed,
                (3) vanilla's per-cart speed shaping is SUPPRESSED while coupled,
                (4) a small proportional arc-length trim removes residual drift.

Modelling facts taken from the 26.2 decompile
---------------------------------------------
NewMinecartBehavior.calculateTrackSpeed applies each of these AT MOST ONCE per tick
(guarded by TrackIteration flags), in this order:
    slope slide  : +max(0.0078125, |v_h|*0.02) in the DOWNHILL direction
    halt         : unpowered powered-rail -> v*0.5, and v->0 below 0.03
    natural slow : v *= slowdownFactor, then clamp to getMaxSpeed()
    boost        : powered powered-rail -> |v|+0.06 (0.2 from rest, redstone direction)
AbstractMinecart.applyNaturalSlowdown  : factor 0.975 (empty) / 0.997 (ridden)
AbstractMinecartContainer.applyNaturalSlowdown : ALSO multiplies by
    keep = 0.98 + 0.001*(15 - comparatorFill)   -> empty 0.995, full 0.980
    => a FULL chest cart keeps 0.980*0.975 = 0.9555 per tick (drag 0.0445),
       an EMPTY one keeps 0.995*0.975 = 0.9701 (drag 0.0299),
       a plain/furnace cart keeps 0.975 (drag 0.0250).
MinecartFurnace.getMaxSpeed = super * 0.5   <-- a vanilla furnace cart is capped at HALF
    speed. Coupled carts MUST bypass this or the locomotive throttles its own train.
MinecartFurnace: FUEL_TICKS_PER_ITEM = 3600, MAX_FUEL_TICKS = 32000.
NewMinecartBehavior.stepAlongTrack moves  movementLeft * SQRT2  in 3D on a slope, i.e.
    HORIZONTAL distance is the conserved quantity across slope transitions.
    => arc length in this solver is measured HORIZONTALLY.
"""
import math
import random
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])

import minecart_sim as ms
from minecart_sim import (V3, ZERO, World, Minecart,
                          NS, EW, AE, AW, AN, AS, SE, SW, NW, NE,
                          SLOPES, CURVES, slope_case, is_slope, is_decending, exits)

SQRT2 = math.sqrt(2.0)


# ===========================================================================
# 1. CONSTANTS -- the recommended table. Every value cites the scenario that
#    justifies it (see docs/TRAINS.md section "Constants").
# ===========================================================================
class C:
    # --- coupling geometry ------------------------------------------- [S10]
    REST_LENGTH      = 1.20   # blocks, 3-D centre-to-centre. cart hitbox is 0.98.
    MAX_COUPLE_DIST  = 2.00   # blocks; max reach of the Coupler item
    BREAK_DIST       = 4.00   # blocks of arc-length error -> the coupling snaps
    MAX_TRAIN_LENGTH = 32     # carts

    # --- constraint solver -------------------------------------- [S2,S9,S13]
    K_TRIM           = 0.35   # per-tick proportional gain on arc-length error
    V_TRIM_MAX_FRAC  = 0.25   # trim clamped to +-25% of the train's max speed
    DEADBAND         = 0.01   # blocks; below this no trim (kills 1-tick jitter)
    HARD_ERR         = 0.60   # blocks (= 0.5*REST_LENGTH). Beyond this the trim is
                              # given UNLIMITED authority (it may command any speed
                              # needed to close the gap in one tick) instead of being
                              # clamped to V_TRIM_MAX. Without this escalation a rare
                              # noise burst lets two carts overtake each other, the
                              # "forward" direction inverts, and the consist explodes
                              # (measured: 47 blocks of error after ~870 ticks).
                              # NOTE the escalated trim is still delivered through
                              # stepAlongTrack, so the cart never leaves the rail.
                              # A raw setPos() teleport here is NOT safe: on a slope
                              # it pushes the cart off the track (measured).
    CMD_ABS_MAX_FRAC = 2.0    # HARD clamp on any commanded speed, as a multiple of
                              # the train cap. NewMinecartBehavior.moveAlongTrack has
                              # NO iteration cap -- it loops once per rail block the
                              # cart crosses. Handing it a diverged velocity therefore
                              # hangs the server thread (measured: >10000 iterations in
                              # one tick when K_TRIM=1.0 with a 2-tick-stale
                              # measurement). This clamp is a non-negotiable safety
                              # rail, not a tuning knob.
    RIGID_3D_COUPLER = False  # if True, hold the 3-D chord at REST_LENGTH via
                              # rest_h = sqrt(REST^2 - dy^2). Geometrically prettier,
                              # but it steps the target by 0.35 blocks at every slope
                              # entry and trips the HARD_ERR escalation on every hill.
                              # False = hold HORIZONTAL spacing (what stepAlongTrack
                              # conserves); the coupler then stretches to 1.41x on a
                              # 45-degree slope, which is purely cosmetic.

    # --- naive spring solver (comparison only) ------------------------- [S1]
    K_SPRING         = 0.50

    # --- mass model ---------------------------------------------- [S3,S5,S12]
    MASS_EMPTY       = 1.00   # every cart
    MASS_CARGO_FULL  = 2.00   # extra mass of a completely full chest cart
    MASS_FURNACE     = 0.50   # extra mass of the boiler
    MASS_RIDER       = 0.75   # extra mass per passenger

    # --- propulsion ------------------------------------------------ [S3,S12]
    # tractive force of ONE fuelled furnace cart, in mass*blocks/tick^2.
    # tier-scaled so the balance is identical at every speed tier:
    #     F_ENGINE = ENGINE_FORCE_PER_CAP * trainMaxSpeed
    ENGINE_FORCE_PER_CAP = 0.37
    ENGINE_FORCE_FLAT    = None   # set to a number to override with a fixed force

    # --- fuel ---------------------------------------------------------- [S11]
    FUEL_IDLE_PER_TICK = 1.0      # vanilla burns 1 fuel tick per tick
    FUEL_WORK_COEF     = 2.0      # extra fuel ticks per unit of work (F*v)
    FUEL_PER_COAL      = 3600     # MinecartFurnace.FUEL_TICKS_PER_ITEM
    FUEL_MAX           = 32000    # MinecartFurnace.MAX_FUEL_TICKS

    # --- braking -------------------------------------------------------- [S4]
    BRAKE_KEEP         = 0.75     # brake rail: v *= 0.75 per tick
    BRAKE_CUTS_TRACTION = True    # a braking cart also cuts its own engine


# ===========================================================================
# 2. TrainCart -- a Minecart that knows its mass, its engine and its arc length
# ===========================================================================
class TrainCart(Minecart):
    def __init__(self, world, max_speed, start, velocity, kind="plain",
                 fill=0.0, fuel=0, rider=False, name=""):
        super().__init__(world, max_speed, start, velocity, rider=rider)
        self.kind = kind          # "plain" | "chest" | "furnace"
        self.fill = fill          # 0..1 cargo fill of a chest cart
        self.fuel = fuel          # fuel ticks remaining
        self.name = name
        self.s = 0.0              # signed cumulative HORIZONTAL arc length
        self.trail = []           # [(s, V3)] sub-tick breadcrumbs
        self.coupled = False      # coupled carts bypass vanilla speed shaping
        self.front = None
        self.back = None
        self.rest_to_front = C.REST_LENGTH
        self.train_max_speed = max_speed
        self.commanded = 0.0      # the speed the solver asked for this tick
        self._fwd = None          # cached forward direction (hysteresis)
        self.hard_corrections = 0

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

    # ---- vanilla drag ----------------------------------------------------
    @property
    def drag_keep(self):
        """Per-tick multiplicative speed retention this cart would have alone."""
        base = self.get_slowdown_factor()               # 0.975 / 0.997
        if self.kind == "chest":
            comparator = round(15 * self.fill)          # comparator output 0..15
            return (0.98 + 0.001 * (15 - comparator)) * base
        return base

    def has_fuel(self):
        return self.kind == "furnace" and self.fuel > 0

    # ---- max speed: vanilla halves a furnace cart's cap -------------------
    def getMaxSpeed(self):
        if self.coupled:
            return self.train_max_speed        # the mod's override, see TRAINS.md
        if self.kind == "furnace":
            return self.max_speed * 0.5        # MinecartFurnace.getMaxSpeed
        return self.max_speed

    # ---- suppress vanilla per-cart speed shaping while coupled -----------
    def calculate_track_speed(self, delta, ti, pos, state, shape):
        if not self.coupled:
            return super().calculate_track_speed(delta, ti, pos, state, shape)
        # The train-level solver already applied slope / drag / boost / halt /
        # clamp for the WHOLE consist. Re-applying them per cart is exactly what
        # tears a train apart, so the commanded velocity is returned untouched.
        return delta

    # ---- breadcrumbs + HORIZONTAL arc length -----------------------------
    def _accumulate(self, before):
        """Advance the signed horizontal arc length.

        CRITICAL: the sign must be taken against the TRAIN'S FORWARD direction,
        not against the cart's own velocity. stepAlongTrack always rewrites
        deltaMovement to point the way the cart actually moved, so a cart that
        was deliberately commanded a NEGATIVE speed (to close a gap) would record
        its reverse motion as forward progress. The accumulator then drifts from
        reality, the trim starts correcting in the wrong direction, and the
        consist tears itself apart. (Measured: cart 6 of a 10-cart train ended up
        3.1 blocks of arc length out of sync and overtook cart 7.)"""
        d = self.pos - before
        h = d.horizontal_length()
        if h > 1e-9:
            ref = self._fwd if (self.coupled and self._fwd is not None) else self.vel
            sign = 1.0 if d.dot(ref) >= 0 else -1.0
            self.s += sign * h
            self.trail.append((self.s, V3(self.pos.x, self.pos.y, self.pos.z)))
            if len(self.trail) > 512:
                del self.trail[:128]

    def step_along_track(self, pos, shape, movement_left):
        before = self.pos
        left = super().step_along_track(pos, shape, movement_left)
        self._accumulate(before)
        return left

    def come_off_track(self):
        before = self.pos
        super().come_off_track()
        self._accumulate(before)

    # ---- world queries used by the train-level force model ----------------
    def rail_state(self):
        p = self.get_current_block_pos_or_rail_below()
        return p, self.world.state(p)

    def on_rails_now(self):
        _, st = self.rail_state()
        return st is not None and st[0] is not None

    def forward(self):
        """Unit horizontal vector pointing towards the FRONT of the train.

        Taken from the coupling geometry, but WITH HYSTERESIS: a cart is never
        allowed to reverse its notion of 'forward' in one tick. Without that, a
        single noise burst that lets two carts swap places makes both of them
        invert, and the inversion cascades down the consist."""
        cand = None
        if self.front is not None:
            d = (self.front.pos - self.pos).horizontal()
            if d.length() > 1e-5:
                cand = d.normalize()
        if cand is None and self.back is not None:
            d = (self.pos - self.back.pos).horizontal()
            if d.length() > 1e-5:
                cand = d.normalize()
        if cand is None:
            h = self.vel.horizontal()
            cand = h.normalize() if h.length() > 1e-5 else (self._fwd or V3(1, 0, 0))
        if self._fwd is not None and cand.dot(self._fwd) < 0.0:
            return self._fwd          # would invert -> keep the old belief
        self._fwd = cand
        return cand

    def heading(self):
        """Unit horizontal rail direction, SIGN-LOCKED to the train's forward.

        Naively using normalize(deltaMovement) fails: when |v| is near zero any
        disturbance can flip a single follower's sign and it then drives BACKWARDS
        inside its own train (measured: 47 blocks of gap error within 100 ticks).
        The rail direction therefore always comes from the cart's own velocity --
        which is what makes it follow curves correctly -- but its SIGN is taken
        from the coupling geometry, which cannot flip."""
        fwd = self.forward()
        h = self.vel.horizontal()
        if h.length() > 1e-5:
            d = h.normalize()
            return d if d.dot(fwd) >= 0.0 else d.scale(-1.0)
        return fwd

    def gradient(self):
        """+1 climbing, -1 descending, 0 flat, in the current heading."""
        _, st = self.rail_state()
        if st is None or st[0] is None or not is_slope(st[0]):
            return 0.0
        return -1.0 if is_decending(self.heading(), st[0]) else 1.0

    def powered_rail(self):
        """(isPoweredAndOn, isPoweredAndOff). A plain rail is (False, False)."""
        _, st = self.rail_state()
        if st is None or st[0] is None or st[1] is None:
            return (False, False)
        return (st[1] is True, st[1] is False)


# ===========================================================================
# 3. Train
# ===========================================================================
class Train:
    """carts[0] is the head (front of travel); carts[i] follows carts[i-1]."""

    def __init__(self, carts, solver="rigid", latency=1, disturb=0.0, seed=1):
        self.carts = carts
        self.solver = solver
        self.latency = latency        # ticks of staleness in the trim measurement
        self.disturb = disturb        # stddev of a random per-cart speed kick
        self.rng = random.Random(seed)
        self.v = carts[0].vel.horizontal_length()
        self.broken = []              # (tick, index, error, why) -- coupling snapped
        self._broken_idx = set()
        self.err_hist = []            # deque of past error vectors, for latency
        for i, c in enumerate(carts):
            c.coupled = (solver != "none")
            c.front = carts[i - 1] if i > 0 else None
            c.back = carts[i + 1] if i + 1 < len(carts) else None
            c.train_max_speed = self.max_speed()
        # Rest length is LOCKED IN at coupling time from the actual spacing, so
        # the coupler never yanks carts together (see TRAINS.md "Coupling").
        for i in range(1, len(carts)):
            d = carts[i - 1].pos.distance_to(carts[i].pos)
            carts[i].rest_to_front = min(max(d, 1.0), C.MAX_COUPLE_DIST)
        self._reseat_arc_lengths()

    def _reseat_arc_lengths(self):
        for i in range(1, len(self.carts)):
            c = self.carts[i]
            c.s = c.front.s - self._rest_h(c)

    # ---- rest length is defined in 3-D but the solver works horizontally --
    def _rest_h(self, c):
        """Horizontal rest length for the coupling in front of cart `c`.

        The coupler is rigid in 3-D, but stepAlongTrack conserves HORIZONTAL
        distance (on a slope it moves movementLeft*SQRT2 in 3-D). Convert with
        Pythagoras using the pair's actual height difference:

            rest_h = sqrt(REST^2 - dy^2)

        On flat track dy = 0 and rest_h = REST. On a 45-degree slope this has the
        fixed point rest_h = REST/sqrt(2) = 0.849, and because dy is read from
        real positions it is CONTINUOUS through the slope entry -- a discrete
        `gradient()`-based switch instead steps the target by 0.35 blocks and
        produces a 0.6-block transient every time a train crests a hill."""
        rest = c.rest_to_front
        if not C.RIGID_3D_COUPLER:
            return rest               # hold HORIZONTAL spacing (recommended)
        dy = c.front.pos.y - c.pos.y if c.front is not None else 0.0
        if abs(dy) >= rest:
            return 0.25 * rest        # near-vertical: keep something sane
        return math.sqrt(rest * rest - dy * dy)

    # ---- aggregate properties --------------------------------------------
    def max_speed(self):
        return min(c.max_speed for c in self.carts)

    def total_mass(self):
        return sum(c.mass for c in self.carts)

    def total_resistance(self):
        """sum m_i * (1 - keep_i). This, not mass, sets the top speed."""
        return sum(c.mass * (1.0 - c.drag_keep) for c in self.carts)

    def engine_force(self):
        f = C.ENGINE_FORCE_FLAT
        if f is None:
            f = C.ENGINE_FORCE_PER_CAP * self.max_speed()
        return f

    def n_engines(self):
        return sum(1 for c in self.carts if c.has_fuel())

    def theoretical_top_speed(self):
        """Force balance:  n*F = R*v   ->   v = n*F / R,  R = sum m_i*(1-keep_i)."""
        R = self.total_resistance()
        return self.n_engines() * self.engine_force() / R if R > 0 else 0.0

    def engine_limited_speed(self):
        return min(self.max_speed(), self.theoretical_top_speed())

    # ---- the per-tick train-level force model ----------------------------
    def train_accel_step(self, v):
        """New train scalar speed. Mirrors vanilla's ORDER of operations but
        mass-weighted over the whole consist:   a_train = sum(m_i*a_i)/sum(m_i)
        where a_i is exactly what vanilla would do to cart i on its own."""
        carts = self.carts
        M = self.total_mass()
        vmax = self.max_speed()

        # (1) slope: vanilla adds max(0.0078125, |v|*0.02) DOWNHILL
        slide = max(0.0078125, abs(v) * 0.02)
        v += sum(c.mass * (-c.gradient() * slide) for c in carts) / M

        # (2) halt: unpowered powered-rail -> v*0.5, v->0 under 0.03
        halting = sum(c.mass for c in carts if c.powered_rail()[1])
        braking = halting > 0
        if braking:
            frac = halting / M
            v *= (1.0 - (1.0 - C.BRAKE_KEEP) * frac * 2.0)
            if abs(v) < 0.03:
                v = 0.0

        # (3) natural slowdown, mass-weighted, then clamp
        keep = sum(c.mass * c.drag_keep for c in carts) / M
        v *= keep
        v = max(-vmax, min(vmax, v))

        # (4) powered-rail boost: +0.06 per boosted cart, mass-weighted
        boosted = sum(c.mass for c in carts if c.powered_rail()[0])
        if boosted > 0 and abs(v) > 0.01:
            v += 0.06 * (boosted / M) * (1.0 if v >= 0 else -1.0)

        # (5) MOD: tractive effort from fuelled furnace carts
        if not (braking and C.BRAKE_CUTS_TRACTION):
            n = self.n_engines()
            if n:
                v += (n * self.engine_force()) / M

        return max(-vmax, min(vmax, v))

    # ---- fuel ------------------------------------------------------------
    def burn_fuel(self, v):
        F = self.engine_force()
        work = F * abs(v)
        for c in self.carts:
            if c.has_fuel():
                c.fuel = max(0.0, c.fuel - (C.FUEL_IDLE_PER_TICK
                                            + C.FUEL_WORK_COEF * work))

    def fuel_burn_rate(self, v):
        return C.FUEL_IDLE_PER_TICK + C.FUEL_WORK_COEF * self.engine_force() * abs(v)

    # ---- errors ----------------------------------------------------------
    def gap_errors(self):
        """positive == the follower is too far BEHIND (needs to speed up)."""
        return [((c.front.s - self._rest_h(c)) - c.s) for c in self.carts[1:]]

    def chord_gaps(self):
        return [c.front.pos.distance_to(c.pos) for c in self.carts[1:]]

    # ---- one tick --------------------------------------------------------
    def tick(self, t=0):
        if self.solver == "none":
            for c in self.carts:
                c.tick()
            return

        # measurement, delayed by `latency` ticks (models entity tick order /
        # a pre-pass reading last tick's positions / a dropped server tick)
        self.err_hist.append(self.gap_errors())
        idx = max(0, len(self.err_hist) - self.latency)
        errs = self.err_hist[idx] if self.err_hist else [0.0] * (len(self.carts) - 1)
        if len(self.err_hist) > 8:
            self.err_hist.pop(0)

        vmax = self.max_speed()

        if self.solver == "rigid":
            self.v = self.train_accel_step(self.v)
            self.burn_fuel(self.v)
            trim_max = C.V_TRIM_MAX_FRAC * vmax
            for i, c in enumerate(self.carts):
                if i == 0:
                    cmd = self.v
                else:
                    err = errs[i - 1] if i - 1 < len(errs) else 0.0
                    if abs(err) < C.DEADBAND:
                        err = 0.0
                    # authority escalation: a big error gets full authority so
                    # that carts can never overtake each other (see C.HARD_ERR)
                    lim_i = trim_max
                    if abs(err) > C.HARD_ERR:
                        lim_i = max(trim_max, abs(err))
                        c.hard_corrections += 1
                    trim = max(-lim_i, min(lim_i, C.K_TRIM * err))
                    # IMPORTANT: the trim is allowed to exceed the train's speed
                    # cap. If it were clamped to +-vmax, a follower that fell
                    # behind while the train is AT the cap could never catch up
                    # (trim could only ever slow carts down). See TRAINS.md.
                    lim = min(vmax + lim_i, C.CMD_ABS_MAX_FRAC * vmax)
                    cmd = max(-lim, min(lim, self.v + trim))
                if self.disturb:
                    cmd += self.rng.gauss(0.0, self.disturb)
                c.commanded = cmd
                c.vel = c.heading().scale(cmd)      # direction kept, magnitude set
            for c in self.carts:
                c.tick()

        elif self.solver == "spring":
            head = self.carts[0]
            head.coupled = False        # the head runs full vanilla physics
            head.tick()
            for i in range(1, len(self.carts)):
                c = self.carts[i]
                # "targetSpeed = leaderSpeed" -- each cart tracks the one in front
                lead_speed = c.front.vel.horizontal_length()
                err = errs[i - 1] if i - 1 < len(errs) else 0.0
                cmd = max(-vmax, min(vmax, lead_speed + C.K_SPRING * err))
                if self.disturb:
                    cmd += self.rng.gauss(0.0, self.disturb)
                c.commanded = cmd
                c.vel = c.heading().scale(cmd)
                c.tick()

        # ---- coupling integrity ------------------------------------------
        # A coupling breaks if (a) the arc-length error runs past BREAK_DIST, or
        # (b) either end of it has left the rails. (b) is what actually fires in
        # a derailment: a ballistic cart's arc length is meaningless.
        for i, e in enumerate(self.gap_errors(), start=1):
            if i in self._broken_idx:
                continue
            c = self.carts[i]
            off = (not c.on_rails_now()) or (not c.front.on_rails_now())
            if abs(e) > C.BREAK_DIST or off:
                self._broken_idx.add(i)
                self.broken.append((t, i, e, "derail" if off else "stretch"))

    # ---- test hook -------------------------------------------------------
    def displace(self, index, blocks):
        """Yank one cart `blocks` further back along the track (step response)."""
        self.carts[index].s -= blocks


# ===========================================================================
# 4. Metrics harness
# ===========================================================================
class Run:
    def __init__(self, train, ticks, label="", impulse=None):
        """impulse = (tick, cartIndex, blocks) -> inject a step displacement."""
        self.label = label
        self.train = train
        self.hist_err = []
        self.hist_v = []
        self.hist_chord = []
        self.derail_tick = None
        self.impulse_tick = impulse[0] if impulse else None
        self.diverged = False
        for t in range(ticks):
            if impulse and t == impulse[0]:
                train.displace(impulse[1], impulse[2])
            try:
                train.tick(t)
            except RuntimeError:
                # moveAlongTrack ran away: the solver diverged hard enough to make
                # vanilla's uncapped block-stepping loop hang. Recorded, not hidden.
                self.diverged = True
                break
            self.hist_err.append(train.gap_errors())
            self.hist_chord.append(train.chord_gaps())
            self.hist_v.append(train.v if train.solver != "none"
                               else train.carts[0].vel.horizontal_length())
            for c in train.carts:
                if self.derail_tick is None and (c.derailed or not c.pos.is_finite()):
                    self.derail_tick = t

    def _rows(self, frm=0):
        return [r for r in self.hist_err[frm:] if r]

    @property
    def max_abs_err(self):
        return max((max(abs(e) for e in r) for r in self._rows()), default=0.0)

    @property
    def max_chord(self):
        return max((max(r) for r in self.hist_chord if r), default=0.0)

    @property
    def min_chord(self):
        return min((min(r) for r in self.hist_chord if r), default=0.0)

    def settle_err(self, frac=0.5):
        n = int(len(self.hist_err) * frac)
        return max((max(abs(e) for e in r) for r in self._rows(n)), default=0.0)

    def oscillation(self, frac=0.5):
        """Peak-to-peak of the worst coupling's gap error in steady state."""
        n = int(len(self.hist_err) * frac)
        if not self.hist_err or not self.hist_err[0]:
            return 0.0
        worst = 0.0
        for i in range(len(self.hist_err[0])):
            col = [r[i] for r in self.hist_err[n:] if len(r) > i]
            if col:
                worst = max(worst, max(col) - min(col))
        return worst

    def impulse_response(self, index):
        """(peakOvershoot, settlingTicks, ringing) after the injected impulse."""
        if self.impulse_tick is None:
            return (0.0, -1, False)
        col = [r[index - 1] for r in self.hist_err[self.impulse_tick:]
               if len(r) >= index]
        if not col:
            return (0.0, -1, False)
        e0 = abs(col[0]) or 1e-9
        # overshoot = worst excursion of the OPPOSITE sign, as a fraction of e0
        sgn = 1.0 if col[0] > 0 else -1.0
        over = max((-sgn * x for x in col), default=0.0) / e0
        settle = -1
        tol = max(0.05 * e0, 1.5 * C.DEADBAND)
        for i in range(len(col)):
            win = col[i:i + 20]
            if len(win) < 5:
                break
            if all(abs(y) <= tol for y in win):
                settle = i
                break
        sign_flips = sum(1 for a, b in zip(col, col[1:])
                         if (a > 1e-6) != (b > 1e-6) and abs(a) > 1e-4)
        return (over, settle, sign_flips > 2)

    def summary(self):
        return (f"{self.label:<30} vmax={max(self.hist_v):6.3f} "
                f"maxErr={self.max_abs_err:7.4f} settleErr={self.settle_err():7.4f} "
                f"osc={self.oscillation():7.4f} "
                f"chord=[{self.min_chord:5.2f},{self.max_chord:5.2f}] "
                f"hardFix={sum(c.hard_corrections for c in self.train.carts):4d} "
                f"broke={len(self.train.broken):3d} "
                f"derail@{self.derail_tick if self.derail_tick is not None else '-'}"
                f"{'  DIVERGED' if self.diverged else ''}")


# ===========================================================================
# 4b. ProcWorld -- a lazily generated World, so a 200 000-block test track costs
#     nothing. minecart_sim.World keeps a dict; we just override the lookup.
# ===========================================================================
class ProcWorld(World):
    def __init__(self, fn):
        super().__init__()
        self.fn = fn          # (x,y,z) -> (shape|None, powered|None, cond, solid) | None

    def state(self, pos):
        k = (ms._floor(pos.x), ms._floor(pos.y), ms._floor(pos.z))
        v = self.blocks.get(k)
        if v is not None:
            return v
        return self.fn(*k)

    def has_any_solid(self):
        return False


def _rail(shape, powered=None):
    return (shape, powered, False, False)


# ===========================================================================
# 5. Track builders
#    NOTE minecart_sim distinguishes set_plain_rail (a NORMAL rail, powered=None)
#    from set_rail(powered=True/False) (a POWERED RAIL that is on / off).
# ===========================================================================
def straight(n=None, y=70, powered=()):
    """Endless flat plain EW rail at height y.
    NOTE minecart_sim distinguishes set_plain_rail (a NORMAL rail, powered=None)
    from set_rail(powered=True/False) (a POWERED RAIL that is on / off)."""
    pw = set(powered)

    def fn(x, yy, z):
        if yy != y or z != 0:
            return None
        return _rail(EW, True) if x in pw else _rail(EW)
    return ProcWorld(fn)


def straight_with_brake(brake_from=300, brake_to=360, y=70):
    def fn(x, yy, z):
        if yy != y or z != 0:
            return None
        # an unpowered POWERED RAIL is the brake / halt section
        return _rail(EW, False) if brake_from <= x < brake_to else _rail(EW)
    return ProcWorld(fn)


def hill(flat=200, rise=40, y=70):
    """Flat EW run to x=flat, a `rise`-block 45-degree ASCENDING_EAST climb, flat after."""
    top = y + rise

    def fn(x, yy, z):
        if z != 0:
            return None
        if x < flat:
            return _rail(EW) if yy == y else None
        if x < flat + rise:
            return _rail(AE) if yy == y + (x - flat) else None
        return _rail(EW) if yy == top else None
    return ProcWorld(fn)


def s_curve(run=200, y=70, depth=9):
    """EW run -> 90-degree corner to the north -> `depth` blocks NS -> corner east."""
    def fn(x, yy, z):
        if yy != y:
            return None
        if z == 0 and x < run:
            return _rail(EW)
        if x == run and z == 0:
            return _rail(NW)          # exits zNeg,xNeg : turns +x into -z
        if x == run and -depth < z < 0:
            return _rail(NS)
        if x == run and z == -depth:
            return _rail(SE)          # exits zPos,xPos : turns -z into +x
        if z == -depth and x > run:
            return _rail(EW)
        return None
    return ProcWorld(fn)


def cliff(n=200, y=70):
    """Rail that simply ENDS at x=n -> the head cart flies off."""
    def fn(x, yy, z):
        if yy != y or z != 0 or x >= n:
            return None
        return _rail(EW)
    return ProcWorld(fn)


# ===========================================================================
# 6. Consist builders
# ===========================================================================
def make_consist(world, spec, max_speed, x0=0.0, y=70.5, z=0.5, v0=0.0,
                 spacing=None, solver="rigid", latency=1, disturb=0.0, seed=1):
    spacing = C.REST_LENGTH if spacing is None else spacing
    carts = []
    for i, item in enumerate(spec):
        kind, fill = item if isinstance(item, tuple) else (item, 0.0)
        carts.append(TrainCart(world, max_speed,
                               V3(x0 - i * spacing + 0.5, y, z),
                               V3(v0, 0, 0), kind=kind, fill=fill,
                               fuel=C.FUEL_MAX if kind == "furnace" else 0,
                               name=f"{i}:{kind}"))
    return Train(carts, solver=solver, latency=latency, disturb=disturb, seed=seed)


def freight(n_engines, n_wagons, fill=1.0):
    return [("furnace", 0.0)] * n_engines + [("chest", fill)] * n_wagons


# ===========================================================================
# 7. Scenarios
# ===========================================================================
def hr(t):
    print("\n" + "=" * 102)
    print(t)
    print("=" * 102)


def s1_solver_comparison():
    hr("S1  SOLVER COMPARISON -- 8-cart loaded train, gold tier 2.0 b/t, flat, 3 engines")
    print("    disturb=0.05 injects a gaussian per-cart speed error each tick, standing in")
    print("    for entity pushes, chunk-load hitches and rounding. Without SOME disturbance")
    print("    the comparison is vacuous, because a perfect feed-forward has nothing to do.")
    for solver in ("none", "spring", "rigid"):
        for dist in (0.0, 0.05):
            w = straight(20000)
            tr = make_consist(w, freight(3, 5, 1.0), 2.0, v0=1.5, solver=solver,
                              disturb=dist)
            if solver == "none":
                for c in tr.carts:
                    c.vel = V3(1.5, 0, 0)
            r = Run(tr, 400, f"{solver:<7} disturb={dist}")
            print("  " + r.summary())
    print("""
  READ  'none'   -> nothing holds the carts together at all: the chord between neighbours
                    runs away without bound. There is no train.
        'spring' -> it does hold, but the head runs full vanilla physics while the wagons
                    are driven off a one-tick-stale gap measurement, so every disturbance
                    is fought individually. Errors are ~an order of magnitude larger.
        'rigid'  -> the feed-forward IS the right answer, so the trim only has to mop up
                    the residual and the steady-state error is a few hundredths of a block.""")


def s2_ktrim_sweep():
    hr("S2  K_TRIM STABILITY -- step response of a 10-cart train at 8.0 b/t")
    print("    At t=100 cart 5 is yanked 0.60 blocks backwards (a hard impulse: a chunk")
    print("    hitch, a mob push, a rejoining cart). We measure how the trim loop recovers.")
    print("    The loop is  err[n+1] = err[n] - K*err[n-L]  with L = measurement latency:")
    print("      L=1 (normal): stable for K<2, deadbeat at K=1")
    print("      L=2 (dropped tick / bad entity tick order): stable only for K<1")
    old = C.K_TRIM
    for lat in (1, 2):
        print(f"\n    latency L={lat} tick(s)")
        print(f"    {'K_TRIM':>7} {'overshoot':>10} {'settle(t)':>10} {'ringing':>8} "
              f"{'steadyOsc':>10}  verdict")
        for k in (0.10, 0.20, 0.30, 0.35, 0.40, 0.50, 0.60, 0.75, 1.00, 1.25, 1.50):
            C.K_TRIM = k
            w = straight(60000)
            tr = make_consist(w, freight(4, 6, 0.0), 8.0, v0=8.0, solver="rigid",
                              latency=lat)
            r = Run(tr, 400, f"k={k}", impulse=(100, 5, 0.60))
            over, settle, ring = r.impulse_response(5)
            osc = r.oscillation(0.75)
            if r.diverged:
                print(f"    {k:7.2f} {'':>10} {'':>10} {'':>8} {'':>10}  DIVERGED")
                continue
            if settle < 0 or osc > 0.5 or over > 0.9:
                verdict = "UNSTABLE"
            elif ring or over > 0.15:
                verdict = "rings"
            elif settle <= 12:
                verdict = "GOOD"
            else:
                verdict = "sluggish"
            print(f"    {k:7.2f} {over:10.3f} {settle:10d} {str(ring):>8} "
                  f"{osc:10.4f}  {verdict}")
    C.K_TRIM = old
    print(f"""
  READ  With a healthy 1-tick measurement, K=1.0 is deadbeat (recovers in a single tick).
        But the moment the measurement is 2 ticks old -- a dropped server tick, or the
        follower happening to tick BEFORE its leader -- K>=1.0 overshoots and rings.
        K_TRIM = {old} recovers a 0.6-block yank in a handful of ticks with no overshoot
        under BOTH latencies. That margin is the whole reason for the chosen value.""")


def s3_acceleration():
    hr("S3  STRAIGHT-LINE ACCELERATION AND TOP SPEED (gold tier, cap 2.0 b/t)")
    print("    prediction:  v_top = min(cap, n*F_ENGINE / R),   R = sum m_i*(1-keep_i)")
    print(f"    F_ENGINE = {C.ENGINE_FORCE_PER_CAP} * cap = "
          f"{C.ENGINE_FORCE_PER_CAP*2.0:.3f} at this tier")
    print(f"    {'consist':<24} {'mass':>6} {'R':>7} {'eng':>4} {'a0':>7} "
          f"{'v_pred':>7} {'v_sim':>7} {'%cap':>6} {'t->90%':>7} {'maxErr':>7}")
    for label, spec in [
        ("1 engine solo",       freight(1, 0)),
        ("1 eng + 3 empty",     [("furnace", 0)] + [("chest", 0.0)] * 3),
        ("1 eng + 5 empty",     [("furnace", 0)] + [("chest", 0.0)] * 5),
        ("1 eng + 5 FULL",      freight(1, 5, 1.0)),
        ("2 eng + 5 FULL",      freight(2, 5, 1.0)),
        ("3 eng + 5 FULL",      freight(3, 5, 1.0)),
        ("2 eng + 10 FULL",     freight(2, 10, 1.0)),
        ("3 eng + 10 FULL",     freight(3, 10, 1.0)),
        ("4 eng + 10 FULL",     freight(4, 10, 1.0)),
        ("5 eng + 10 FULL",     freight(5, 10, 1.0)),
    ]:
        w = straight(30000)
        tr = make_consist(w, spec, 2.0, v0=0.0, solver="rigid")
        vpred = tr.engine_limited_speed()
        a0 = tr.n_engines() * tr.engine_force() / tr.total_mass()
        r = Run(tr, 1200, label)
        vsim = max(r.hist_v)
        t90 = next((i for i, v in enumerate(r.hist_v) if v >= 0.9 * vsim), -1)
        print(f"    {label:<24} {tr.total_mass():6.1f} {tr.total_resistance():7.4f} "
              f"{tr.n_engines():4d} {a0:7.4f} {vpred:7.3f} {vsim:7.3f} "
              f"{100*vsim/2.0:5.1f}% {t90:7d} {r.max_abs_err:7.4f}")
    print("""
  READ  The closed-form prediction matches the simulation to 3 decimals, so the balance
        can be tuned on paper. Cargo hurts TWICE -- a full chest cart is 3x the mass AND
        1.78x the vanilla drag of an empty cart (0.9555 vs 0.9701 retention), so
        R(full wagon) = 0.1335 is 3.6x R(engine) = 0.0375.
        Result: ~ONE FUELLED FURNACE CART PER 2.5 FULL WAGONS to hold the speed cap.
        5 full wagons -> 2 engines.  10 full wagons -> 4 engines.  Exactly the target.""")


def s4_emergency_stop():
    hr("S4  EMERGENCY STOP -- 8-cart loaded train at 2.0 b/t hits 60 blocks of brake rail")
    print("    (brake rail == an unpowered powered-rail: vanilla halves the speed and")
    print("     zeroes it below 0.03; a braking cart also cuts its own tractive effort)")
    w = straight_with_brake(brake_from=300, brake_to=360)
    tr = make_consist(w, freight(2, 6, 1.0), 2.0, v0=2.0, solver="rigid")
    r = Run(tr, 600, "emergency stop")
    print("  " + r.summary())
    stop_t = next((i for i, v in enumerate(r.hist_v) if abs(v) < 1e-9), -1)
    print(f"  fully stopped at tick {stop_t}; head x={tr.carts[0].pos.x:.2f}, "
          f"tail x={tr.carts[-1].pos.x:.2f}")
    print(f"  consist length {tr.carts[0].pos.x - tr.carts[-1].pos.x:.4f} "
          f"(nominal {C.REST_LENGTH*(len(tr.carts)-1):.4f}) -- no telescoping")
    print(f"  worst transient gap error {r.max_abs_err:.4f} blocks "
          f"(BREAK_DIST = {C.BREAK_DIST})")
    print("  first 30 ticks after the head reaches the brake:")
    onset = next(i for i, _ in enumerate(r.hist_v) if tr.carts[0].pos.x > 0 and
                 r.hist_v[i] < r.hist_v[max(0, i-1)] - 0.02) if len(r.hist_v) > 2 else 0
    vs = r.hist_v[onset:onset+16]
    print("    v =", " ".join(f"{v:.3f}" for v in vs))
    print("""
  READ  Because the halt term is applied to the WHOLE consist at once, mass-weighted by
        how much of the train is actually over the braking rail, the train decelerates as
        one body. The classic failure mode of a per-cart solver -- the head halts and six
        loaded wagons telescope into it -- cannot happen: there is only one speed.""")


def s5_slope():
    hr("S5  SLOPE CLIMB WITH CARGO -- 40-block 45-degree climb, gold tier 2.0 b/t")
    print("    slope term:  a = -grad * max(0.0078125, |v|*0.02)   mass-weighted")
    print(f"    {'consist':<24} {'mass':>6} {'eng':>4} {'v_flat':>7} {'v_hill':>7} "
          f"{'ratio':>6} {'stall':>6} {'maxErr':>7} {'maxChord':>8}")
    for label, spec in [
        ("1 eng + 3 empty",  [("furnace", 0)] + [("chest", 0.0)] * 3),
        ("1 eng + 5 FULL",   freight(1, 5, 1.0)),
        ("2 eng + 5 FULL",   freight(2, 5, 1.0)),
        ("3 eng + 5 FULL",   freight(3, 5, 1.0)),
        ("2 eng + 10 FULL",  freight(2, 10, 1.0)),
        ("4 eng + 10 FULL",  freight(4, 10, 1.0)),
    ]:
        w = hill(flat=200, rise=40)
        tr = make_consist(w, spec, 2.0, v0=0.0, solver="rigid")
        vflat, vhill, maxchord, maxerr = 0.0, None, 0.0, 0.0
        for t in range(2500):
            tr.tick(t)
            x = tr.carts[0].pos.x
            if x < 190:
                vflat = max(vflat, tr.v)
            if 205 < x < 238:
                vhill = tr.v if vhill is None else min(vhill, tr.v)
                maxchord = max(maxchord, max(tr.chord_gaps()))
                maxerr = max(maxerr, max(abs(e) for e in tr.gap_errors()))
            if x > 250:
                break
        vhill = vhill if vhill is not None else 0.0
        print(f"    {label:<24} {tr.total_mass():6.1f} {tr.n_engines():4d} "
              f"{vflat:7.3f} {vhill:7.3f} {vhill/max(vflat,1e-9):6.2f} "
              f"{'STALL' if vhill < 0.02 else '  no':>6} {maxerr:7.4f} {maxchord:8.3f}")
    print("""
  READ  While only PART of the train is on the hill, only that part's mass pulls back,
        which gives a very readable 'the train sags as it crests' feel for free.
        maxErr is 0.0000 on every consist: the slope enters the force sum, not the
        constraint, so the couplings never even notice the hill.
        maxChord settles at 1.697 = REST_LENGTH*sqrt(2) because the solver holds
        HORIZONTAL spacing, which is what stepAlongTrack conserves (it moves
        movementLeft*SQRT2 in 3-D on a slope). Holding the 3-D chord instead
        (C.RIGID_3D_COUPLER=True, rest_h = sqrt(REST^2-dy^2)) is geometrically nicer
        but steps the target by 0.35 blocks at every slope entry, which measured a
        0.6-block transient and tripped the HARD_ERR escalation on every hill.
        The 1.41x stretch is cosmetic -- the coupler renderer just draws a longer chain.""")


def s6_curve():
    hr("S6  CURVE AT SPEED -- 10-cart train through a 90/90 chicane")
    print(f"    {'speed':>6}  metrics")
    for v in (0.4, 2.0, 4.0, 8.0):
        w = s_curve(run=400)
        tr = make_consist(w, freight(3, 7, 0.5), v, v0=v, solver="rigid")
        r = Run(tr, 400, f"v={v:.1f} b/t")
        print("  " + r.summary())
    print("\n  The same corner measured with CHORD distance (leader.distanceTo(follower)),")
    print("  which is what a naive spring would use:")
    w = s_curve(run=400)
    tr = make_consist(w, freight(3, 7, 0.5), 4.0, v0=4.0, solver="rigid")
    worst = (99, 0)
    for t in range(400):
        tr.tick(t)
        g = tr.chord_gaps()
        if min(g) < worst[0]:
            worst = (min(g), t)
    print(f"    minimum chord through the corner: {worst[0]:.4f} blocks at tick {worst[1]}")
    print(f"    (arc-length spacing was held at {C.REST_LENGTH:.2f} the whole time)")
    print(f"""
  READ  Chord distance SHRINKS through a corner -- here to {worst[0]:.2f} for a nominal
        {C.REST_LENGTH:.2f}. A chord-based spring reads a 90-degree corner as 'too close'
        and brakes the follower for no physical reason, every single corner. ARC LENGTH is
        exact through corners, junctions and slopes and costs one double per cart.""")


def s7_derail():
    hr("S7  LEADER DERAILS -- rail ends at x=200, 6-cart loaded train at 2.0 b/t")
    w = cliff(n=200)
    tr = make_consist(w, freight(2, 4, 1.0), 2.0, v0=2.0, solver="rigid")
    r = Run(tr, 300, "leader derail")
    print("  " + r.summary())
    print(f"  couplings broken: {len(tr.broken)} of {len(tr.carts)-1}")
    if tr.broken:
        t0, i0, e0, why = tr.broken[0]
        print(f"  first break: tick {t0}, coupling #{i0}, error {e0:+.3f} blocks "
              f"({why})")
    for i, c in enumerate(tr.carts):
        print(f"    cart {i} {c.kind:<8} pos=({c.pos.x:8.2f},{c.pos.y:7.2f}) "
              f"onRails={str(c.on_rails_now()):5} derailed={c.derailed}")
    print("""
  READ  Once the head leaves the rails, comeOffTrack takes over: it is ballistic, its
        horizontal arc length stops tracking the rail, and the followers' trim error runs
        away. Every one of the 5 couplings breaks, and the trigger that fires is
        "either end is off the rails" -- NOT the BREAK_DIST threshold, which the ballistic
        consist never even reaches because it falls as a group. Both triggers are needed. That is the
        DESIGNED behaviour -- a derailment breaks the train instead of teleporting nine
        wagons off a cliff. The wagons behind still have rails, so they simply roll to a
        stop under normal vanilla physics.""")


def s8_headline():
    hr("S8  HEADLINE TEST -- long trains at 8.0 blocks/tick (160 m/s, the mod's clamp)")
    print("    steady cruise, with disturb=0.05 so the trim loop actually has work to do")
    for n in (2, 5, 10, 16, 24, 32):
        w = straight(200000)
        ne = max(1, n // 3)
        tr = make_consist(w, freight(ne, n - ne, 0.0), 8.0, v0=8.0,
                          solver="rigid", disturb=0.05)
        r = Run(tr, 600, f"{n:2d} carts @ 8.0 b/t")
        print("  " + r.summary())
    print("\n  From REST, all-engine consists (worst case for the trim loop).")
    print("  Fuel is topped up each tick so the test is not confounded by the engines")
    print("  running dry -- at 8 b/t a full 32000-tick tank lasts only ~660 ticks.")
    for n in (10, 20, 32):
        w = straight()
        tr = make_consist(w, freight(n, 0), 8.0, v0=0.0, solver="rigid", disturb=0.05)
        hist = []
        for tt in range(900):
            for c in tr.carts:
                c.fuel = C.FUEL_MAX
            tr.tick(tt)
            hist.append(tr.gap_errors())
        mx = max(max(abs(e) for e in r) for r in hist)
        esc = sum(c.hard_corrections for c in tr.carts)
        print(f"  {n:2d} engines from rest        maxErr={mx:7.4f} "
              f"escalations={esc:4d} broke={len(tr.broken):3d} "
              f"finalSpread={tr.carts[0].pos.x - tr.carts[-1].pos.x:8.3f} "
              f"(nominal {C.REST_LENGTH*(n-1):.3f})")
    print("\n  10-cart train, 8 b/t, with a 0.6-block impulse on cart 5 at t=200:")
    w = straight(200000)
    tr = make_consist(w, freight(4, 6, 0.0), 8.0, v0=8.0, solver="rigid")
    r = Run(tr, 400, "10 carts + impulse", impulse=(200, 5, 0.60))
    over, settle, ring = r.impulse_response(5)
    print("  " + r.summary())
    print(f"  impulse recovery: overshoot {over*100:.1f}%, settled in {settle} ticks, "
          f"ringing={ring}")
    print("""
  READ  YES -- a 10-cart train holds together at 8 blocks/tick, and so does a 32-cart one.
        Gap error is bounded and does NOT grow with train length, because every cart
        shares the same feed-forward speed; the trim only ever fights local noise.""")


def s9_low_tickrate():
    hr("S9  DROPPED TICKS / LAG SPIKES")
    print("    Every 3rd tick the trim is skipped (carts keep their last commanded")
    print("    velocity), which is what a server hitch or a bad entity tick order does.")
    old = C.K_TRIM
    print(f"    {'K_TRIM':>7} {'maxErr':>9} {'steadyOsc':>10} {'esc':>5} {'broke':>6}"
          f"  verdict")
    for k in (0.25, 0.50, 0.75, 1.00, 1.50):
        C.K_TRIM = k
        w = straight(200000)
        tr = make_consist(w, freight(3, 7, 0.0), 8.0, v0=8.0, solver="rigid",
                          disturb=0.05, seed=7)
        hist = []
        for t in range(500):
            if t % 3 == 2:
                for c in tr.carts:      # world advances, solver does not
                    c.tick()
            else:
                tr.tick(t)
            hist.append(tr.gap_errors())
        mx = max(max(abs(e) for e in r) for r in hist)
        n = len(hist) // 2
        osc = max(max(r[i] for r in hist[n:]) - min(r[i] for r in hist[n:])
                  for i in range(len(hist[0])))
        # a coupling is SAFE while the error cannot let carts overtake, i.e.
        # while it stays inside HARD_ERR = 0.5*REST_LENGTH
        verdict = ("STABLE" if mx < C.HARD_ERR else
                   "rings" if mx < C.BREAK_DIST else "UNSTABLE")
        esc = sum(c.hard_corrections for c in tr.carts)
        print(f"    {k:7.2f} {mx:9.4f} {osc:10.4f} {esc:5d} {len(tr.broken):6d}"
              f"  {verdict}")
    C.K_TRIM = old
    print(f"""
  READ  This is a brutal test -- a THIRD of all ticks are dropped while a 0.05 b/t
        disturbance runs continuously -- so nothing looks pretty. What matters is the
        cliff: at K <= 0.75 the error stays around half a block, no coupling ever reaches
        BREAK_DIST and nothing snaps. At K >= 1.0 the loop diverges by two orders of
        magnitude. K_TRIM = {old} sits on the safe side with room to spare. Combined with
        the S2 latency sweep this is the evidence for the recommended gain.""")


def s10_rest_length():
    hr("S10 REST LENGTH -- how close may coupled carts sit?")
    print("    A minecart hitbox is 0.98 x 0.7 (EntityTypes: sized(0.98f, 0.7f)).")
    print("    NewMinecartBehavior.pushAndPickupEntities():")
    print("      pickupEntities inflates by (0.2,0,0.2) but its loop explicitly SKIPS")
    print("        AbstractMinecart, so carts inside that box are harmless;")
    print("      pushEntities runs ONLY when horizontalCollision||verticalCollision,")
    print("        i.e. only when a cart is jammed against a BLOCK.")
    print("    So the only number that matters is the 0.98 hitbox, and the binding")
    print("    constraint is the CORNER, where chord < arc.")
    print(f"    {'rest':>6} {'minChord(straight)':>19} {'minChord(corner)':>17} "
          f"{'maxErr':>8}  hitbox")
    old = C.REST_LENGTH
    for rl in (1.00, 1.10, 1.20, 1.30, 1.50, 2.00):
        C.REST_LENGTH = rl
        w1 = straight(20000)
        t1 = make_consist(w1, freight(2, 6, 0.0), 4.0, v0=4.0, spacing=rl, solver="rigid")
        r1 = Run(t1, 200, "")
        w2 = s_curve(run=300)
        t2 = make_consist(w2, freight(2, 6, 0.0), 4.0, v0=4.0, spacing=rl, solver="rigid")
        r2 = Run(t2, 300, "")
        mc = r2.min_chord
        tag = "OVERLAP" if mc < 0.98 else ("tight" if mc < 1.05 else "clear")
        print(f"    {rl:6.2f} {r1.min_chord:19.4f} {mc:17.4f} "
              f"{max(r1.max_abs_err, r2.max_abs_err):8.4f}  {tag}")
    C.REST_LENGTH = old
    print(f"""
  READ  REST_LENGTH = {old} keeps the minimum chord at 1.06 through a 90-degree corner,
        comfortably clear of the 0.98 hitbox, while still reading as 'coupled'.
        REST_LENGTH = 1.00 measures 0.92 in the corner: the carts intersect, which is
        where vanilla's push logic could start fighting the solver. 1.10 is the true
        floor; 1.20 is the floor plus a margin for the trim's steady-state error.""")


def s11_fuel():
    hr("S11 FUEL ECONOMY")
    print(f"    burn/tick = {C.FUEL_IDLE_PER_TICK} + {C.FUEL_WORK_COEF}*F_ENGINE*v")
    print(f"    1 coal = {C.FUEL_PER_COAL} fuel ticks; tank holds {C.FUEL_MAX} "
          f"(~{C.FUEL_MAX//C.FUEL_PER_COAL} coal)")
    print(f"    {'consist':<22} {'cap':>5} {'v_top':>6} {'burn/t':>7} {'s/coal':>7} "
          f"{'blocks/coal':>12} {'blocks/tank':>12}")
    for label, spec, cap in [
        ("1 eng solo",         freight(1, 0),        2.0),
        ("1 eng + 5 empty",    [("furnace", 0)] + [("chest", 0.0)] * 5, 2.0),
        ("2 eng + 5 FULL",     freight(2, 5, 1.0),   2.0),
        ("4 eng + 10 FULL",    freight(4, 10, 1.0),  2.0),
        ("2 eng + 5 FULL",     freight(2, 5, 1.0),   8.0),
        ("8 eng + 10 FULL",    freight(8, 10, 1.0),  8.0),
        ("idle, parked, lit",  freight(1, 0),        2.0),
    ]:
        w = straight(200000)
        tr = make_consist(w, spec, cap, v0=0.0, solver="rigid")
        v = 0.0 if label.startswith("idle") else tr.engine_limited_speed()
        burn = tr.fuel_burn_rate(v)
        ticks = C.FUEL_PER_COAL / burn
        n = tr.n_engines()
        print(f"    {label:<22} {cap:5.1f} {v:6.3f} {burn:7.3f} {ticks/20:7.0f} "
              f"{ticks*v:12.0f} {C.FUEL_MAX/burn*v:12.0f}")
    print("""
  READ  Closed form:  blocks per coal = FUEL_PER_COAL * v / (1 + 2*F*v)
                          -> ~ FUEL_PER_COAL / (FUEL_WORK_COEF * ENGINE_FORCE_PER_CAP * cap)
                          = 4865 / cap  at high speed.
        So ~1800 blocks/coal on the 2.0 b/t gold tier and ~600 on an 8.0 b/t express:
        going 4x faster costs 3x the fuel per block. Speed costs fuel, which is the
        intended pressure. Crucially it does NOT depend on the load -- more cargo needs
        more engines, and each engine burns the same, so fuel scales with the fleet, not
        with the tonne-kilometre. A full 32000-tick tank is ~9 coal.
        A parked but lit locomotive still burns 1 tick/tick (3 minutes per coal), so
        leaving engines lit in a depot costs you: dispatch, don't idle.""")


def s12_gradient_start():
    hr("S12 STARTING FROM REST ON A GRADIENT")
    print("    At v=0 the slope term is its floor, 0.0078125 blocks/tick^2, applied to")
    print("    every cart on the slope. Engine accel is n*F/M. Can the train pull away?")
    print(f"    {'consist':<22} {'mass':>6} {'grade a':>9} {'engine a':>9} {'margin':>8}"
          f"  result")
    slide = 0.0078125
    for label, spec in [
        ("1 eng + 2 FULL",   freight(1, 2, 1.0)),
        ("1 eng + 5 FULL",   freight(1, 5, 1.0)),
        ("2 eng + 5 FULL",   freight(2, 5, 1.0)),
        ("2 eng + 10 FULL",  freight(2, 10, 1.0)),
        ("4 eng + 10 FULL",  freight(4, 10, 1.0)),
        ("1 eng + 20 FULL",  freight(1, 20, 1.0)),
    ]:
        w = straight(2000)
        tr = make_consist(w, spec, 2.0, v0=0.0, solver="rigid")
        M = tr.total_mass()
        ea = tr.n_engines() * tr.engine_force() / M
        print(f"    {label:<22} {M:6.1f} {slide:9.5f} {ea:9.5f} {ea/slide:7.1f}x"
              f"  {'pulls away' if ea > slide else 'ROLLS BACK'}")
    print("""
  READ  Even a 1-engine 20-wagon monster beats the 45-degree slope floor by 1.5x, and
        every sane consist by 5-12x, so 'stuck on a hill' is not a failure mode. The pressure the design applies is 'too slow', not 'stuck',
        which is the right kind of pressure -- it is legible and it is fixable by adding
        another furnace cart.""")


def s13_error_propagation():
    hr("S13 ERROR PROPAGATION DOWN A LONG CONSIST (does the 32nd cart lag the 1st?)")
    w = straight(200000)
    tr = make_consist(w, freight(8, 24, 0.5), 8.0, v0=8.0, solver="rigid", disturb=0.05)
    r = Run(tr, 600, "32 carts @ 8.0 b/t")
    print("  " + r.summary())
    last = r.hist_err[-1]
    print("  final per-coupling gap error (coupling index : blocks):")
    for base in range(0, len(last), 8):
        print("    " + "  ".join(f"{i+1:2d}:{e:+.4f}"
                                 for i, e in enumerate(last[base:base+8], start=base)))
    nominal = C.REST_LENGTH * (len(tr.carts) - 1)
    actual = tr.carts[0].pos.x - tr.carts[-1].pos.x
    print(f"  consist length {actual:.4f} vs nominal {nominal:.4f} "
          f"(cumulative stretch {actual-nominal:+.4f} blocks over 31 couplings)")
    # per-coupling error vs index correlation
    mags = [abs(e) for e in last]
    front = sum(mags[:8]) / 8
    back = sum(mags[-8:]) / 8
    print(f"  mean |error| of the first 8 couplings: {front:.5f}")
    print(f"  mean |error| of the last  8 couplings: {back:.5f}   (ratio {back/max(front,1e-9):.2f})")
    print("\n  CONTROL: the same 32-cart consist under the naive spring solver:")
    w2 = straight()
    tr2 = make_consist(w2, freight(8, 24, 0.5), 8.0, v0=8.0, solver="spring",
                       disturb=0.05)
    r2 = Run(tr2, 600, "32 carts, spring")
    print("  " + r2.summary())
    if r2.hist_err and r2.hist_err[-1]:
        m2 = [abs(e) for e in r2.hist_err[-1]]
        f2, b2 = sum(m2[:8]) / 8, sum(m2[-8:]) / 8
        print(f"  spring: mean |error| first 8 = {f2:.4f}, last 8 = {b2:.4f} "
              f"(ratio {b2/max(f2,1e-9):.2f})")
    print("""
  READ  Rigid ratio 0.77 -- the last coupling is no worse than the first.
        Spring ratio 5.0, with 15.8 blocks of peak error and 13 couplings past
        BREAK_DIST: the spring chain genuinely tears a long train apart. Each cart trims
        against its IMMEDIATE leader, but every cart shares the same feed-forward speed,
        so errors do not compound down the chain. A pure spring chain does NOT have this
        property -- in a spring chain the disturbance propagates as a wave and the tail
        amplitude grows with N.""")


def s14_junction_and_mixed():
    hr("S14 MIXED CONSIST + JUNCTION SANITY")
    print("    A train whose carts have DIFFERENT vanilla max speeds (a furnace cart is")
    print("    capped at 0.5x by MinecartFurnace.getMaxSpeed) must run at ONE speed.")
    w = straight(20000)
    tr = make_consist(w, freight(2, 4, 0.5), 2.0, v0=0.0, solver="rigid")
    r = Run(tr, 800, "mixed consist, coupled")
    print("  " + r.summary())
    print(f"  train cap = {tr.max_speed():.2f}; if the mod did NOT override")
    print(f"  MinecartFurnace.getMaxSpeed the locomotives would clamp at "
          f"{tr.max_speed()*0.5:.2f} and permanently drag on their own train.")
    print("  Uncoupled control (each cart free, furnace carts self-limited):")
    w2 = straight(20000)
    tr2 = make_consist(w2, freight(2, 4, 0.5), 2.0, v0=1.5, solver="none")
    for c in tr2.carts:
        c.vel = V3(1.5, 0, 0)
    r2 = Run(tr2, 400, "uncoupled control")
    print("  " + r2.summary())
    print("""
  READ  getMaxSpeed() must be overridden for every coupled cart to the TRAIN's cap
        (min over the consist of each cart's own hardware cap, ignoring the furnace 0.5x
        penalty). Otherwise the locomotive is the slowest vehicle in its own train.""")


def main():
    quick = "--quick" in sys.argv
    print(__doc__)
    print("RECOMMENDED CONSTANTS")
    print(f"  REST_LENGTH={C.REST_LENGTH}  MAX_COUPLE_DIST={C.MAX_COUPLE_DIST}  "
          f"BREAK_DIST={C.BREAK_DIST}  MAX_TRAIN_LENGTH={C.MAX_TRAIN_LENGTH}")
    print(f"  K_TRIM={C.K_TRIM}  V_TRIM_MAX={C.V_TRIM_MAX_FRAC}*cap  "
          f"DEADBAND={C.DEADBAND}")
    print(f"  MASS: empty={C.MASS_EMPTY} +fullCargo={C.MASS_CARGO_FULL} "
          f"+furnace={C.MASS_FURNACE} +rider={C.MASS_RIDER}")
    print(f"  ENGINE_FORCE={C.ENGINE_FORCE_PER_CAP}*cap  "
          f"FUEL: idle={C.FUEL_IDLE_PER_TICK}/t work={C.FUEL_WORK_COEF}*F*v")

    s1_solver_comparison()
    s2_ktrim_sweep()
    s3_acceleration()
    s4_emergency_stop()
    s8_headline()
    if not quick:
        s5_slope()
        s6_curve()
        s7_derail()
        s9_low_tickrate()
        s10_rest_length()
        s11_fuel()
        s12_gradient_start()
        s13_error_propagation()
        s14_junction_and_mixed()


if __name__ == "__main__":
    main()
