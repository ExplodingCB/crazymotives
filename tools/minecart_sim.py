#!/usr/bin/env python3
"""
minecart_sim.py -- Minecraft 26.2 NewMinecartBehavior ("Minecart Improvements") simulator.

AUDITED PORT (see tools/SIM_AUDIT.md).  Sources verified against:
  /tmp/mcdec/net/minecraft/world/entity/vehicle/minecart/{NewMinecartBehavior,AbstractMinecart,MinecartBehavior}.java
  /tmp/mcdec/net/minecraft/world/phys/Vec3.java
  /tmp/mcdec/net/minecraft/world/entity/Entity.java (applyGravity)
  javap of NewMinecartBehavior$1 / OldMinecartBehavior$1 (the $SwitchMap RailShape ordinal table)

Verified facts baked in here (do not "simplify" them away):
  * $SwitchMap case 1=ASCENDING_EAST, 2=ASCENDING_WEST, 3=ASCENDING_NORTH, 4=ASCENDING_SOUTH
    (read from bytecode, identical in both NewMinecartBehavior$1 and OldMinecartBehavior$1).
  * Vec3.normalize() returns ZERO when length < 1.0E-5f (NOT 1e-4).
  * Mth.SQRT_OF_TWO is a *float* = 1.4142135381698608 when widened to double.
  * AbstractMinecart.getDefaultGravity() = 0.04 (0.005 in water); Entity.applyGravity adds -gravity to y.
  * NewMinecartBehavior.getSlowdownFactor() = 0.997 ridden / 0.975 empty.
  * AbstractMinecart.applyNaturalSlowdown multiplies (f, 0.0, f) -> ZEROES Y, then *0.95 in water.
  * AbstractMinecart.getMaxSpeed(level) simply delegates to behavior.getMaxSpeed(level).
    NewMinecartBehavior.getMaxSpeed = gamerule maxMinecartSpeed (default 8, range 1..1000)
      * (inWater ? 0.5 : 1.0) / 20.0.   => vanilla default 0.4 b/t, gamerule ceiling 50.0 b/t.
  * AbstractMinecart.getRedstoneDirection only handles RailShape.EAST_WEST and NORTH_SOUTH exactly;
    slopes and curves return Vec3.ZERO.
  * EXITS: NS(zNeg,zPos) EW(xNeg,xPos) AE(xNegBelow,xPos) AW(xNeg,xPosBelow)
           AN(zNeg,zPosBelow) AS(zNegBelow,zPos) SE(zPos,xPos) SW(zPos,xNeg)
           NW(zNeg,xNeg) NE(zNeg,xPos)

Public API (unchanged from the previous revision, plus additions):
    World()          .set_rail(x,y,z,shape,powered=True) .set_conductor(x,y,z)
                     .set_solid(x,y,z)            [new]
                     .state(pos) .is_rail(pos) .shape(pos) .is_conductor(pos)
    Minecart(world, max_speed, start, velocity, rider=False)
                     .tick()  -> None or a string diagnostic ("NaN")
                     .pos .vel .on_rails .derailed .nan_path_hits [new]
    build_track()    -> the original EW+AE+EW demo track
    V3, exits(), is_decending(), slope_case(), NS/EW/AE/AW/AN/AS/SE/SW/NW/NE

`powered` tri-state on set_rail:
    True  -> POWERED_RAIL, powered   (boost)
    False -> POWERED_RAIL, unpowered (halt)
    None  -> plain RAIL              (neither)

KNOWN OMISSIONS (assessed in SIM_AUDIT.md, none change the conclusions for an
empty cart on a clean track):
  * pushAndPickupEntities / the AbstractMinecart.move double-move (needs other entities)
  * client-side lerp (cosmetic) and all rotation/flip bookkeeping (cosmetic; setRotation
    has no effect on translation in NewMinecartBehavior)
  * block collision is modelled only approximately, and only if you place solid blocks
    (see Minecart.collide / World.set_solid); vanilla uses MinecartCollisionContext which
    ignores the block *below* the current rail and, on a slope, the block in the ascending
    direction.  Rails themselves are noCollission.
"""
import math

# ---------------------------------------------------------------- constants
GRAVITY = 0.04
GRAVITY_IN_WATER = 0.005
# Mth.SQRT_OF_TWO is a float; Java widens it to double before use in stepAlongTrack.
SQRT_OF_TWO = float(__import__("struct").unpack("f", __import__("struct").pack("f", math.sqrt(2.0)))[0])
EPS = 1.0e-5           # (double)1.0E-5f in the decompile
ON_RAIL_Y_OFFSET = 0.1
OPPOSING_SLOPES_REST_AT_SPEED_THRESHOLD = 0.005


def _floor(v):
    return int(math.floor(v))


def _jdiv(a, b):
    """Java double division semantics (x/0.0 -> +/-Infinity or NaN)."""
    if b == 0.0:
        if a != a or a == 0.0:
            return float("nan")
        return math.copysign(float("inf"), a) * math.copysign(1.0, b)
    return a / b


def _jmul(a, b):
    """Java double multiply; 0 * Infinity -> NaN (Python agrees, but be explicit)."""
    if (a == 0.0 and math.isinf(b)) or (b == 0.0 and math.isinf(a)):
        return float("nan")
    return a * b


class V3:
    """net.minecraft.world.phys.Vec3 (verified against Vec3.java)."""
    __slots__ = ("x", "y", "z")

    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = float(x), float(y), float(z)

    def __add__(self, o):
        return V3(self.x + o.x, self.y + o.y, self.z + o.z)

    def __sub__(self, o):
        return V3(self.x - o.x, self.y - o.y, self.z - o.z)

    def __mul__(self, s):
        if isinstance(s, V3):
            return V3(self.x * s.x, self.y * s.y, self.z * s.z)
        return V3(self.x * s, self.y * s, self.z * s)

    def add(self, x, y, z):
        return V3(self.x + x, self.y + y, self.z + z)

    def multiply(self, sx, sy, sz):
        return V3(self.x * sx, self.y * sy, self.z * sz)

    def dot(self, o):
        return self.x * o.x + self.y * o.y + self.z * o.z

    def length(self):
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def length_sq(self):
        return self.x * self.x + self.y * self.y + self.z * self.z

    lengthSqr = length_sq

    def horizontal(self):
        return V3(self.x, 0.0, self.z)

    def horizontal_length(self):
        return math.sqrt(self.x * self.x + self.z * self.z)

    horizontalDistance = horizontal_length

    def horizontal_length_sq(self):
        return self.x * self.x + self.z * self.z

    horizontalDistanceSqr = horizontal_length_sq

    def normalize(self):
        # Vec3.normalize(): if (dist < (double)1.0E-5f) return ZERO;
        d = self.length()
        return V3(0.0, 0.0, 0.0) if d < EPS else V3(self.x / d, self.y / d, self.z / d)

    def scale(self, s):
        return V3(self.x * s, self.y * s, self.z * s)

    def distance_to(self, o):
        return (self - o).length()

    def distance_to_sq(self, o):
        return (self - o).length_sq()

    def is_finite(self):
        return all(math.isfinite(c) for c in (self.x, self.y, self.z))

    def __repr__(self):
        return "(%.4f,%.4f,%.4f)" % (self.x, self.y, self.z)


ZERO = V3(0, 0, 0)
SQRT2 = SQRT_OF_TWO  # backwards-compatible alias

NS, EW, AE, AW, AN, AS = "NS", "EW", "AE", "AW", "AN", "AS"
SE, SW, NW, NE = "SE", "SW", "NW", "NE"
SLOPES = {AE, AW, AN, AS}
CURVES = {SE, SW, NW, NE}
ALL_SHAPES = {NS, EW, AE, AW, AN, AS, SE, SW, NW, NE}

# AbstractMinecart.EXITS -- verified verbatim.
_EXITS = {
    NS: (V3(0, 0, -1), V3(0, 0, 1)),
    EW: (V3(-1, 0, 0), V3(1, 0, 0)),
    AE: (V3(-1, -1, 0), V3(1, 0, 0)),
    AW: (V3(-1, 0, 0), V3(1, -1, 0)),
    AN: (V3(0, 0, -1), V3(0, -1, 1)),
    AS: (V3(0, -1, -1), V3(0, 0, 1)),
    SE: (V3(0, 0, 1), V3(1, 0, 0)),
    SW: (V3(0, 0, 1), V3(-1, 0, 0)),
    NW: (V3(0, 0, -1), V3(-1, 0, 0)),
    NE: (V3(0, 0, -1), V3(1, 0, 0)),
}


def exits(shape):
    return _EXITS[shape]


def slope_case(shape):
    """$SwitchMap index, read from NewMinecartBehavior$1/OldMinecartBehavior$1 bytecode."""
    return {AE: 1, AW: 2, AN: 3, AS: 4}.get(shape, 0)


def is_slope(shape):
    return shape in SLOPES


def is_decending(movement, shape):
    c = slope_case(shape)
    if c == 1:
        return movement.x < 0.0
    if c == 2:
        return movement.x > 0.0
    if c == 3:
        return movement.z > 0.0
    if c == 4:
        return movement.z < 0.0
    return False


# ---------------------------------------------------------------- world
class World:
    """blocks[(x,y,z)] = (shape or None, powered or None, conductor bool, solid bool)

    Back-compat: state() still returns a 4-tuple whose first three elements match
    the old 3-tuple layout, so `b[0]`, `b[1]`, `b[2]` indexing keeps working.
    """

    def __init__(self):
        self.blocks = {}

    def set_rail(self, x, y, z, shape, powered=True):
        self.blocks[(x, y, z)] = (shape, powered, False, False)

    def set_plain_rail(self, x, y, z, shape):
        self.blocks[(x, y, z)] = (shape, None, False, False)

    def set_conductor(self, x, y, z):
        # a redstone conductor is also a solid block
        self.blocks[(x, y, z)] = (None, None, True, True)

    def set_solid(self, x, y, z):
        self.blocks[(x, y, z)] = (None, None, False, True)

    def _key(self, pos):
        return (_floor(pos.x), _floor(pos.y), _floor(pos.z))

    def state(self, pos):
        return self.blocks.get(self._key(pos))

    def is_rail(self, pos):
        b = self.state(pos)
        return b is not None and b[0] is not None

    def shape(self, pos):
        b = self.state(pos)
        return None if b is None else b[0]

    def is_conductor(self, pos):
        b = self.state(pos)
        return b is not None and b[2]

    def is_solid(self, pos):
        b = self.state(pos)
        return b is not None and b[3]

    def has_any_solid(self):
        return any(b[3] for b in self.blocks.values())


# ---------------------------------------------------------------- minecart
class Minecart:
    """AbstractMinecart + NewMinecartBehavior.

    max_speed        -- the ENTITY's getMaxSpeed(level), i.e. what a mixin on
                        AbstractMinecart.getMaxSpeed would return.  Used by
                        calculateTrackSpeed's clamp and by comeOffTrack.
    behavior_max_speed -- NewMinecartBehavior.getMaxSpeed(level).  In vanilla this
                        IS the entity value (the entity method just delegates).  It is
                        exposed separately so you can model a mixin that only hooks the
                        entity method: it is used ONLY for the lerp-step weight, which
                        is client interpolation and has no effect on server physics.
    """

    WIDTH = 0.98
    HEIGHT = 0.7

    def __init__(self, world, max_speed, start, velocity, rider=False,
                 behavior_max_speed=None, in_water=False):
        self.world = world
        self.max_speed = max_speed
        self.behavior_max_speed = max_speed if behavior_max_speed is None else behavior_max_speed
        self.rider = rider
        self.in_water = in_water
        self.pos = start
        self.vel = velocity
        self.on_rails = False
        self.first_tick = True
        self.alive = True
        self.on_ground = False
        self.horizontal_collision = False
        self.vertical_collision = False
        self.flipped = False
        # diagnostics
        self.derailed = False           # went off rails after having been on them
        self.nan_path_hits = 0          # times the vanilla Infinity/NaN division was taken
        self.max_iterations = 0         # worst-case moveAlongTrack iteration count
        self.collision_hits = 0         # times approximate block collision clipped a move
        self.iteration_cap = 10000      # safety net; vanilla has NO cap

    # ---- entity plumbing -------------------------------------------------
    def getMaxSpeed(self):
        """AbstractMinecart.getMaxSpeed(ServerLevel) -- what the mod mixin hooks."""
        return self.max_speed

    def getBehaviorMaxSpeed(self):
        """NewMinecartBehavior.getMaxSpeed(ServerLevel)."""
        return self.behavior_max_speed

    def get_slowdown_factor(self):
        return 0.997 if self.rider else 0.975

    def get_default_gravity(self):
        return GRAVITY_IN_WATER if self.in_water else GRAVITY

    def apply_gravity(self):
        g = self.get_default_gravity()
        if g != 0.0:
            self.vel = self.vel.add(0.0, -g, 0.0)

    def apply_natural_slowdown(self, m):
        f = self.get_slowdown_factor()
        m = m.multiply(f, 0.0, f)
        if self.in_water:
            m = m.scale(0.95)
        return m

    def get_current_block_pos_or_rail_below(self):
        """AbstractMinecart.getCurrentBlockPosOrRailBelow, experimental branch."""
        xt, yt, zt = _floor(self.pos.x), _floor(self.pos.y), _floor(self.pos.z)
        y = self.pos.y - ON_RAIL_Y_OFFSET - EPS
        if self.world.is_rail(V3(xt, _floor(y), zt)):
            yt = _floor(y)
        return V3(xt, yt, zt)

    # ---- movement / collision -------------------------------------------
    def bbox(self, pos):
        hw = self.WIDTH / 2.0
        return (pos.x - hw, pos.y, pos.z - hw, pos.x + hw, pos.y + self.HEIGHT, pos.z + hw)

    def _ignored_collision_blocks(self):
        """MinecartCollisionContext.setupContext."""
        ignore = set()
        p = self.get_current_block_pos_or_rail_below()
        if self.world.is_rail(p):
            ignore.add((_floor(p.x), _floor(p.y) - 1, _floor(p.z)))
            sh = self.world.shape(p)
            off = {AE: (1, 0, 0), AW: (-1, 0, 0), AN: (0, 0, -1), AS: (0, 0, 1)}.get(sh)
            if off:
                ignore.add((_floor(p.x) + off[0], _floor(p.y) + off[1], _floor(p.z) + off[2]))
        return ignore

    def collide(self, delta):
        """Approximate Entity.collide (axis-separated sweep, y then x then z).

        Only active when the world actually contains solid blocks, so pure-rail
        scenarios behave exactly like the unobstructed vanilla case.  Uses
        MinecartCollisionContext's ignore set (block below the current rail, plus the
        block in the ascending direction on a slope).  Rails themselves are noCollission
        and are never solid here.
        """
        self.horizontal_collision = False
        self.vertical_collision = False
        if not self.world.has_any_solid():
            self.on_ground = False
            return delta
        ignore = self._ignored_collision_blocks()

        def blocked(p):
            x0, y0, z0, x1, y1, z1 = self.bbox(p)
            for bx in range(_floor(x0 + 1e-7), _floor(x1 - 1e-7) + 1):
                for by in range(_floor(y0 + 1e-7), _floor(y1 - 1e-7) + 1):
                    for bz in range(_floor(z0 + 1e-7), _floor(z1 - 1e-7) + 1):
                        if (bx, by, bz) in ignore:
                            continue
                        if self.world.is_solid(V3(bx, by, bz)):
                            return True
            return False

        def sweep(base, axis, v):
            """Largest |t| <= |v| along `axis` from `base` that is not blocked."""
            def at(t):
                return base.add(t if axis == 0 else 0.0,
                                t if axis == 1 else 0.0,
                                t if axis == 2 else 0.0)
            if v == 0.0 or not blocked(at(v)):
                return v, False
            lo, hi = 0.0, v
            for _ in range(30):
                mid = (lo + hi) / 2.0
                if blocked(at(mid)):
                    hi = mid
                else:
                    lo = mid
            return lo, True

        base = self.pos
        dy, hit_y = sweep(base, 1, delta.y)
        base = base.add(0.0, dy, 0.0)
        dx, hit_x = sweep(base, 0, delta.x)
        base = base.add(dx, 0.0, 0.0)
        dz, hit_z = sweep(base, 2, delta.z)

        self.vertical_collision = hit_y
        self.horizontal_collision = hit_x or hit_z
        self.on_ground = hit_y and delta.y < 0.0
        if hit_y or hit_x or hit_z:
            self.collision_hits += 1
        return V3(dx, dy, dz)

    def move(self, delta):
        """AbstractMinecart.move(MoverType.SELF, delta), experimental branch.
        The double-move / pushAndPickupEntities path needs other entities and is omitted."""
        d = self.collide(delta)
        self.pos = self.pos + d

    # ---- NewMinecartBehavior.adjustToRails -------------------------------
    def adjust_to_rails(self, target, instant=False):
        if not self.world.is_rail(target):
            return
        shape = self.world.shape(target)
        exit0, exit1 = exits(shape)
        e0 = exit0.scale(0.5)
        e1 = exit1.scale(0.5)
        h_out = e0.horizontal()
        h_in = e1.horizontal()
        if (self.vel.length() > EPS and self.vel.dot(h_out) < self.vel.dot(h_in)) or is_decending(h_in, shape):
            h_out, h_in = h_in, h_out
        prev = self.pos
        bottom_center = V3(_floor(target.x) + 0.5, _floor(target.y), _floor(target.z) + 0.5)
        in_corner = (e0.x != e1.x) and (e0.z != e1.z)
        if in_corner:
            f01 = e1 - e0
            f0p = (prev - bottom_center) - e0
            travel = f01.scale(f01.dot(f0p) / f01.dot(f01))
            tpos = bottom_center + e0 + travel
        else:
            z_snap = (e0 - e1).x != 0.0
            x_snap = (e0 - e1).z != 0.0
            tpos = V3(bottom_center.x if x_snap else prev.x,
                      float(_floor(target.y)),
                      bottom_center.z if z_snap else prev.z)
        self.pos = prev + (tpos - prev)
        if e0.y != e1.y:
            in_pos = bottom_center + h_in
            d = in_pos.distance_to(self.pos)
            self.pos = self.pos.add(0.0, d + ON_RAIL_Y_OFFSET, 0.0)
        else:
            self.pos = self.pos.add(0.0, ON_RAIL_Y_OFFSET, 0.0)

    # ---- calculateTrackSpeed pieces --------------------------------------
    def calculate_slope_speed(self, delta, shape):
        slide = max(0.0078125, delta.horizontal_length() * 0.02)
        if self.in_water:
            slide *= 0.2
        c = slope_case(shape)
        if c == 1:
            return delta.add(-slide, 0.0, 0.0)
        if c == 2:
            return delta.add(slide, 0.0, 0.0)
        if c == 3:
            return delta.add(0.0, 0.0, slide)
        if c == 4:
            return delta.add(0.0, 0.0, -slide)
        return delta

    def calculate_player_input_speed(self, delta):
        """calculatePlayerInputSpeed: needs a ServerPlayer passenger with move intent.
        Not modelled (no rider input); returns delta unchanged, which matches an
        empty cart or a rider with no input."""
        return delta

    def calculate_halt_track_speed(self, delta, state):
        # if (!state.is(POWERED_RAIL) || state.getValue(POWERED)) return delta;
        if state is None or state[0] is None or state[1] is None or state[1]:
            return delta
        if delta.length() < 0.03:
            return ZERO
        return delta.scale(0.5)

    def get_redstone_direction(self, pos):
        """AbstractMinecart.getRedstoneDirection -- EAST_WEST / NORTH_SOUTH ONLY."""
        b = self.world.state(pos)
        if b is None or b[0] is None or b[1] is not True:
            return ZERO
        shape = b[0]
        if shape == EW:
            if self.world.is_conductor(pos.add(-1, 0, 0)):
                return V3(1, 0, 0)
            if self.world.is_conductor(pos.add(1, 0, 0)):
                return V3(-1, 0, 0)
        elif shape == NS:
            if self.world.is_conductor(pos.add(0, 0, -1)):
                return V3(0, 0, 1)
            if self.world.is_conductor(pos.add(0, 0, 1)):
                return V3(0, 0, -1)
        return ZERO

    def calculate_boost_track_speed(self, delta, pos, state):
        if state is None or state[0] is None or state[1] is not True:
            return delta
        if delta.length() > 0.01:
            return delta.normalize().scale(delta.length() + 0.06)
        power = self.get_redstone_direction(pos)
        if power.length_sq() <= 0.0:
            return delta
        return power.scale(delta.length() + 0.2)

    def calculate_track_speed(self, delta, ti, pos, state, shape):
        new_delta = delta
        if not ti["hasGainedSlopeSpeed"]:
            sloped = self.calculate_slope_speed(new_delta, shape)
            if sloped.horizontal_length_sq() != new_delta.horizontal_length_sq():
                ti["hasGainedSlopeSpeed"] = True
                new_delta = sloped
        if ti["firstIteration"]:
            pim = self.calculate_player_input_speed(new_delta)
            if pim.horizontal_length_sq() != new_delta.horizontal_length_sq():
                ti["hasHalted"] = True
                new_delta = pim
        if not ti["hasHalted"]:
            halted = self.calculate_halt_track_speed(new_delta, state)
            if halted.horizontal_length_sq() != new_delta.horizontal_length_sq():
                ti["hasHalted"] = True
                new_delta = halted
        if ti["firstIteration"]:
            new_delta = self.apply_natural_slowdown(new_delta)
            if new_delta.length_sq() > 0.0:
                speed = min(new_delta.length(), self.getMaxSpeed())
                new_delta = new_delta.normalize().scale(speed)
        if not ti["hasBoosted"]:
            boosted = self.calculate_boost_track_speed(new_delta, pos, state)
            if boosted.horizontal_length_sq() != new_delta.horizontal_length_sq():
                ti["hasBoosted"] = True
                new_delta = boosted
        return new_delta

    # ---- stepAlongTrack ---------------------------------------------------
    def rest_at_v_shape(self, cur, new):
        if (self.vel.length_sq() < OPPOSING_SLOPES_REST_AT_SPEED_THRESHOLD
                and is_slope(new)
                and is_decending(self.vel, cur)
                and not is_decending(self.vel, new)):
            self.vel = ZERO
            return True
        return False

    def step_along_track(self, pos, shape, movement_left):
        if movement_left < EPS:
            return 0.0
        old_position = self.pos
        exit0, exit1 = exits(shape)
        movement = self.vel.horizontal()
        if movement.length() < EPS:
            self.vel = ZERO
            return 0.0
        in_hill = exit0.y != exit1.y
        h_in = exit1.scale(0.5).horizontal()
        h_out = exit0.scale(0.5).horizontal()
        if movement.dot(h_out) < movement.dot(h_in):
            h_out = h_in
        bottom_center = V3(_floor(pos.x) + 0.5, _floor(pos.y), _floor(pos.z) + 0.5)
        out_pos = bottom_center + h_out
        out_pos = out_pos.add(0.0, ON_RAIL_Y_OFFSET, 0.0)
        out_pos = out_pos + h_out.normalize().scale(EPS)
        if in_hill and not is_decending(movement, shape):
            out_pos = out_pos.add(0.0, 1.0, 0.0)
        towards_out = (out_pos - self.pos).normalize()
        # VANILLA, verbatim:
        #     movement = towardsOut.scale(movement.length() / towardsOut.horizontalDistance());
        # If towardsOut is purely vertical (or ZERO, i.e. the cart is already exactly at
        # outPosition) this is a division by 0.0, which in Java yields Infinity/NaN and
        # propagates straight into the entity position.  Reproduce it, and record it.
        h = towards_out.horizontal_length()
        if h == 0.0:
            self.nan_path_hits += 1
        factor = _jdiv(movement.length(), h)
        movement = V3(_jmul(towards_out.x, factor),
                      _jmul(towards_out.y, factor),
                      _jmul(towards_out.z, factor))
        new_position = old_position + movement.normalize().scale(
            movement_left * (SQRT_OF_TWO if in_hill else 1.0))
        if old_position.distance_to_sq(out_pos) <= old_position.distance_to_sq(new_position):
            movement_left = (out_pos - new_position).horizontal_length()
            new_position = out_pos
        else:
            movement_left = 0.0
        self.move(new_position - old_position)
        new_block = V3(_floor(new_position.x), _floor(new_position.y), _floor(new_position.z))
        if in_hill:
            if self.world.is_rail(new_block):
                if self.rest_at_v_shape(shape, self.world.shape(new_block)):
                    return 0.0
            hdist = out_pos.horizontal().distance_to(self.pos.horizontal())
            project_y = out_pos.y + (hdist if is_decending(movement, shape) else -hdist)
            if self.pos.y < project_y:
                self.pos = V3(self.pos.x, project_y, self.pos.z)
        if self.pos.distance_to(old_position) < EPS and new_position.distance_to(old_position) > EPS:
            self.vel = ZERO
            return 0.0
        self.vel = movement
        return movement_left

    # ---- comeOffTrack -----------------------------------------------------
    def come_off_track(self):
        max_speed = self.getMaxSpeed()
        m = self.vel
        self.vel = V3(max(-max_speed, min(max_speed, m.x)), m.y,
                      max(-max_speed, min(max_speed, m.z)))
        if self.on_ground:
            self.vel = self.vel.scale(0.5)
        self.move(self.vel)
        if not self.on_ground:
            self.vel = self.vel.scale(0.95)   # AbstractMinecart.getAirDrag() = 0.95f

    # ---- moveAlongTrack ---------------------------------------------------
    def move_along_track(self, trace=False):
        ti = {"movementLeft": 0.0, "firstIteration": True,
              "hasGainedSlopeSpeed": False, "hasHalted": False, "hasBoosted": False}
        iters = 0
        while (ti["firstIteration"] or ti["movementLeft"] > EPS) and self.alive:
            iters += 1
            if iters > self.iteration_cap:
                raise RuntimeError("moveAlongTrack exceeded %d iterations (vanilla has no cap)"
                                   % self.iteration_cap)
            initial = self.vel
            pos = self.get_current_block_pos_or_rail_below()
            state = self.world.state(pos)
            on_rails = state is not None and state[0] is not None
            if self.on_rails != on_rails:
                self.on_rails = on_rails
                self.adjust_to_rails(pos, False)
                if not on_rails:
                    self.derailed = True
            if on_rails:
                shape = state[0]
                new_delta = self.calculate_track_speed(initial.horizontal(), ti, pos, state, shape)
                if ti["firstIteration"]:
                    ti["movementLeft"] = new_delta.horizontal_length()
                else:
                    ti["movementLeft"] += new_delta.horizontal_length() - initial.horizontal_length()
                self.vel = new_delta
                before = self.pos
                ti["movementLeft"] = self.step_along_track(pos, shape, ti["movementLeft"])
                if trace:
                    print("    it%d blk=(%d,%d,%d) %s v=%s %s -> %s left=%.5f"
                          % (iters, _floor(pos.x), _floor(pos.y), _floor(pos.z), shape,
                             new_delta, before, self.pos, ti["movementLeft"]))
            else:
                self.come_off_track()
                ti["movementLeft"] = 0.0
                if trace:
                    print("    it%d OFF RAILS pos=%s v=%s" % (iters, self.pos, self.vel))
            if not math.isfinite(ti["movementLeft"]):
                # NaN/Inf movementLeft would loop forever in vanilla too; bail out loudly.
                raise RuntimeError("movementLeft became %r (NaN path)" % ti["movementLeft"])
            ti["firstIteration"] = False
        self.max_iterations = max(self.max_iterations, iters)

    # ---- tick -------------------------------------------------------------
    def tick(self, trace=False):
        """NewMinecartBehavior.tick(), server side."""
        pos = self.get_current_block_pos_or_rail_below()
        state = self.world.state(pos)
        if self.first_tick:
            self.on_rails = state is not None and state[0] is not None
            self.adjust_to_rails(pos, True)
        self.apply_gravity()
        self.move_along_track(trace=trace)
        self.first_tick = False
        if not self.pos.is_finite():
            return "NaN"
        return None


# ---------------------------------------------------------------- demo track
def build_track():
    """flat EW y=70 (x 0..4), ASCENDING_EAST at x=5 y=70, flat EW y=71 (x 6..15)."""
    w = World()
    for x in range(0, 5):
        w.set_rail(x, 70, 0, EW, powered=True)
    w.set_rail(5, 70, 0, AE, powered=True)
    for x in range(6, 16):
        w.set_rail(x, 71, 0, EW, powered=True)
    w.set_conductor(-1, 70, 0)
    return w


if __name__ == "__main__":
    for name, speed in [("vanilla 0.4", 0.4), ("5x golden 2.0", 2.0), ("20x HSR 8.0", 8.0)]:
        w = build_track()
        c = Minecart(w, speed, V3(0.5, 70.5, 0.5), V3(speed, 0, 0))
        print("--- %s ---" % name)
        for t in range(30):
            r = c.tick()
            print("t=%2d pos=(%.3f,%.3f,%.3f) v=(%.3f,%.3f,%.3f) rails=%s%s"
                  % (t + 1, c.pos.x, c.pos.y, c.pos.z, c.vel.x, c.vel.y, c.vel.z,
                     c.on_rails, "  <-- " + r if r else ""))
            if r or c.pos.x > 14:
                break
        print("   derailed=%s nan_hits=%d max_iters=%d\n"
              % (c.derailed, c.nan_path_hits, c.max_iterations))
