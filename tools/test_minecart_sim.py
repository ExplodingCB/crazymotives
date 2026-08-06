#!/usr/bin/env python3
"""
test_minecart_sim.py -- assertion suite for tools/minecart_sim.py (NewMinecartBehavior)
and tools/minecart_sim_classic.py (OldMinecartBehavior), Minecraft 26.2.

Plain python3, no pytest required:      python3 tools/test_minecart_sim.py
Exits non-zero on the first failure summary.

Every number asserted here is either (a) read directly out of the decompiled 26.2
source / bytecode, or (b) produced by the simulator and cross-checked against a
closed-form hand calculation stated in the test.
"""
import math
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import minecart_sim as N
import minecart_sim_classic as C
from minecart_sim import (V3, World, EW, NS, AE, AW, AN, AS, SE, SW, NW, NE,
                          exits, is_decending, slope_case, SQRT_OF_TWO)

_results = []


def test(fn):
    _results.append(fn)
    return fn


def approx(a, b, tol=1e-6, what=""):
    assert abs(a - b) <= tol, "%s: %r != %r (tol %g)" % (what or "approx", a, b, tol)


# ------------------------------------------------------------------ tracks
def flat_powered(n=200, y=70, powered=True):
    w = World()
    for x in range(-2, n):
        w.set_rail(x, y, 0, EW, powered=powered)
    return w


def ascending_track(slope_x=20, y=70, length=120, powered=None):
    """flat y (x < slope_x) -> ASCENDING_EAST at (slope_x, y) -> flat y+1 (x > slope_x)."""
    w = World()
    for x in range(-2, slope_x):
        w.set_rail(x, y, 0, EW, powered=powered)
    w.set_rail(slope_x, y, 0, AE, powered=powered)
    for x in range(slope_x + 1, slope_x + length):
        w.set_rail(x, y + 1, 0, EW, powered=powered)
    return w


def descending_track(slope_x=20, y=71, length=120, powered=None):
    """flat y (x < slope_x) -> ASCENDING_WEST at (slope_x, y-1) -> flat y-1.
    ASCENDING_WEST has its HIGH edge on the west, so travelling east goes down."""
    w = World()
    for x in range(-2, slope_x):
        w.set_rail(x, y, 0, EW, powered=powered)
    w.set_rail(slope_x, y - 1, 0, AW, powered=powered)
    for x in range(slope_x + 1, slope_x + length):
        w.set_rail(x, y - 1, 0, EW, powered=powered)
    return w


def staircase(start_x=20, y=70, steps=3, length=120, powered=None):
    w = World()
    for x in range(-2, start_x):
        w.set_rail(x, y, 0, EW, powered=powered)
    for i in range(steps):
        w.set_rail(start_x + i, y + i, 0, AE, powered=powered)
    for x in range(start_x + steps, start_x + steps + length):
        w.set_rail(x, y + steps, 0, EW, powered=powered)
    return w


def run(cart, ticks, stop_x=None, stop_z=None):
    for t in range(ticks):
        r = cart.tick()
        assert r is None, "tick %d returned %s (pos=%s)" % (t, r, cart.pos)
        assert cart.pos.is_finite(), "non-finite position at tick %d: %s" % (t, cart.pos)
        if stop_x is not None and cart.pos.x > stop_x:
            return t
        if stop_z is not None and cart.pos.z < stop_z:
            return t
    return ticks


# ================================================================== ground truth
@test
def t01_exits_table_matches_AbstractMinecart_EXITS():
    """AbstractMinecart.EXITS, verified verbatim from the decompile."""
    expect = {
        NS: ((0, 0, -1), (0, 0, 1)),
        EW: ((-1, 0, 0), (1, 0, 0)),
        AE: ((-1, -1, 0), (1, 0, 0)),
        AW: ((-1, 0, 0), (1, -1, 0)),
        AN: ((0, 0, -1), (0, -1, 1)),
        AS: ((0, -1, -1), (0, 0, 1)),
        SE: ((0, 0, 1), (1, 0, 0)),
        SW: ((0, 0, 1), (-1, 0, 0)),
        NW: ((0, 0, -1), (-1, 0, 0)),
        NE: ((0, 0, -1), (1, 0, 0)),
    }
    for shape, (e0, e1) in expect.items():
        a, b = exits(shape)
        assert (a.x, a.y, a.z) == e0 and (b.x, b.y, b.z) == e1, shape


@test
def t02_switchmap_case_indices_from_bytecode():
    """javap NewMinecartBehavior$1 / OldMinecartBehavior$1: both build the SAME table
    1=ASCENDING_EAST 2=ASCENDING_WEST 3=ASCENDING_NORTH 4=ASCENDING_SOUTH."""
    assert (slope_case(AE), slope_case(AW), slope_case(AN), slope_case(AS)) == (1, 2, 3, 4)
    assert slope_case(EW) == 0 and slope_case(NS) == 0 and slope_case(SE) == 0


@test
def t03_isDecending_signs_are_self_consistent_with_exits():
    """A slope's low end is the exit whose y is -1.  Moving toward the low end must be
    'descending' and calculateSlopeSpeed must push in that same direction."""
    cart = N.Minecart(World(), 0.4, V3(0, 0, 0), V3(0, 0, 0))
    for shape in (AE, AW, AN, AS):
        e0, e1 = exits(shape)
        low = e0 if e0.y < 0 else e1
        downhill = V3(low.x, 0, low.z)
        assert is_decending(downhill, shape), shape
        assert not is_decending(downhill.scale(-1), shape), shape
        # slide always pushes downhill
        d = cart.calculate_slope_speed(V3(0, 0, 0), shape)
        assert d.dot(downhill) > 0, "%s slide points uphill" % shape


@test
def t04_vec3_normalize_threshold_is_1e5_not_1e4():
    assert V3(5e-5, 0, 0).normalize().length() > 0.9, "normalize() cut off too early"
    assert V3(5e-6, 0, 0).normalize().length() == 0.0


@test
def t05_sqrt_of_two_is_the_float_constant():
    """Mth.SQRT_OF_TWO is a float; math.sqrt(2.0) is not the same double."""
    approx(SQRT_OF_TWO, 1.4142135381698608, 1e-15, "SQRT_OF_TWO")
    assert SQRT_OF_TWO != math.sqrt(2.0)


@test
def t06_constants():
    c = N.Minecart(World(), 0.4, V3(0, 0, 0), V3(0, 0, 0))
    approx(c.get_default_gravity(), 0.04, 0, "gravity")
    approx(N.Minecart(World(), .4, V3(), V3(), in_water=True).get_default_gravity(), 0.005, 0, "water gravity")
    approx(c.get_slowdown_factor(), 0.975, 0, "empty new slowdown")
    approx(N.Minecart(World(), .4, V3(), V3(), rider=True).get_slowdown_factor(), 0.997, 0, "ridden new slowdown")
    cc = C.ClassicMinecart(World())
    approx(cc.get_slowdown_factor(), 0.96, 0, "empty old slowdown")
    approx(C.ClassicMinecart(World(), rider=True).get_slowdown_factor(), 0.997, 0, "ridden old slowdown")
    # applyNaturalSlowdown zeroes Y
    assert c.apply_natural_slowdown(V3(1, 1, 1)).y == 0.0
    wc = N.Minecart(World(), .4, V3(), V3(), in_water=True)
    approx(wc.apply_natural_slowdown(V3(1, 0, 0)).x, 0.975 * 0.95, 1e-12, "water slowdown")


# ================================================================== NEW behavior
@test
def t10_new_vanilla_flat_powered_holds_046():
    """Closed form: v -> min(0.975*v, maxSpeed) + 0.06.  With maxSpeed = 0.4 (gamerule 8)
    the fixed point is 0.4 + 0.06 = 0.46 blocks/tick, reached on tick 2."""
    w = flat_powered()
    c = N.Minecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    c.tick()
    approx(c.vel.x, 0.45, 1e-12, "tick1 speed")          # 0.4*0.975=0.39 -> +0.06
    for _ in range(40):
        c.tick()
    approx(c.vel.x, 0.46, 1e-12, "steady speed")
    approx(c.pos.y, 70.1, 1e-12, "rail Y (ON_RAIL_Y_OFFSET)")
    assert not c.derailed and c.nan_path_hits == 0


@test
def t11_new_vanilla_climbs_one_block_slope_and_lands_at_correct_Y():
    w = ascending_track(slope_x=20, y=70, powered=True)
    c = N.Minecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    run(c, 400, stop_x=40)
    assert not c.derailed, "vanilla cart derailed on a 1-block slope"
    approx(c.pos.y, 71.1, 1e-9, "top-of-slope Y")
    assert c.on_rails
    assert c.nan_path_hits == 0


@test
def t12_new_2_0_and_8_0_climb_the_same_slope():
    for speed in (2.0, 8.0):
        w = ascending_track(slope_x=20, y=70, powered=True, length=200)
        c = N.Minecart(w, speed, V3(0.5, 70.5, 0.5), V3(speed, 0, 0))
        run(c, 200, stop_x=60)
        assert not c.derailed, "NEW behavior derailed at %.1f b/t" % speed
        approx(c.pos.y, 71.1, 1e-9, "top Y at %.1f b/t" % speed)
        assert c.on_rails and c.nan_path_hits == 0


@test
def t13_new_climbs_at_every_phase_offset_up_to_50_bt():
    """The gamerule ceiling is 1000 -> 50.0 blocks/tick.  Sweep the sub-block phase so
    the result cannot be an artefact of a lucky starting position."""
    for speed in (2.0, 8.0, 16.0, 50.0):
        for i in range(16):
            w = ascending_track(slope_x=20, y=70, powered=True, length=400)
            c = N.Minecart(w, speed, V3(0.5 + i / 16.0, 70.5, 0.5), V3(speed, 0, 0))
            run(c, 200, stop_x=100)
            assert not c.derailed, "derail at %.1f b/t, phase %d" % (speed, i)
            approx(c.pos.y, 71.1, 1e-9, "top Y %.1f/%d" % (speed, i))
            assert c.nan_path_hits == 0


@test
def t14_new_descends_correctly():
    for speed in (0.4, 2.0, 8.0):
        w = descending_track(slope_x=20, y=71, powered=True, length=200)
        c = N.Minecart(w, speed, V3(0.5, 71.5, 0.5), V3(speed, 0, 0))
        run(c, 300, stop_x=60)
        assert not c.derailed, "descent derail at %.1f" % speed
        approx(c.pos.y, 70.1, 1e-9, "bottom Y at %.1f" % speed)


@test
def t15_new_staircase_three_ascending_east_in_a_row():
    for speed in (0.4, 2.0, 8.0):
        w = staircase(start_x=20, y=70, steps=3, powered=True, length=200)
        c = N.Minecart(w, speed, V3(0.5, 70.5, 0.5), V3(speed, 0, 0))
        run(c, 400, stop_x=60)
        assert not c.derailed, "staircase derail at %.1f" % speed
        approx(c.pos.y, 73.1, 1e-9, "staircase top Y at %.1f" % speed)


@test
def t16_new_curves_hold_at_speed():
    """Closed rectangular circuit of 4 corner rails.  Even at 16 b/t the cart stays on."""
    def loop(n=20):
        w = World()
        for x in range(1, n):
            w.set_rail(x, 70, 0, EW, powered=None)
            w.set_rail(x, 70, n, EW, powered=None)
        for z in range(1, n):
            w.set_rail(0, 70, z, NS, powered=None)
            w.set_rail(n, 70, z, NS, powered=None)
        w.set_rail(0, 70, 0, SE, powered=None)
        w.set_rail(n, 70, 0, SW, powered=None)
        w.set_rail(n, 70, n, NW, powered=None)
        w.set_rail(0, 70, n, NE, powered=None)
        return w
    for speed in (0.4, 2.0, 8.0, 16.0):
        c = N.Minecart(loop(), speed, V3(5.5, 70.5, 0.5), V3(speed, 0, 0))
        for _ in range(1500):
            assert c.tick() is None
            assert not c.derailed, "curve derail at %.1f b/t (pos %s)" % (speed, c.pos)
            assert c.nan_path_hits == 0
            if c.vel.horizontal_length() < 1e-6:
                break
        approx(c.pos.y, 70.1, 1e-9, "loop Y")


@test
def t17_new_halt_rail_stops_the_cart():
    """calculateHaltTrackSpeed: unpowered POWERED_RAIL halves the speed, and zeroes it
    below 0.03.  Note it can only fire ONCE per tick (trackIteration.hasHalted)."""
    w = World()
    for x in range(-2, 6):
        w.set_rail(x, 70, 0, EW, powered=None)
    for x in range(6, 200):
        w.set_rail(x, 70, 0, EW, powered=False)
    c = N.Minecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    run(c, 200)
    approx(c.vel.horizontal_length(), 0.0, 0, "halted speed")
    assert c.on_rails and not c.derailed
    assert 6.0 < c.pos.x < 8.0, "stopped at x=%.3f, expected just past the brake" % c.pos.x


@test
def t18_new_plain_rail_neither_boosts_nor_halts():
    w = World()
    for x in range(-2, 200):
        w.set_rail(x, 70, 0, EW, powered=None)   # plain RAIL
    c = N.Minecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    c.tick()
    approx(c.vel.x, 0.4 * 0.975, 1e-12, "plain rail = pure friction")


@test
def t19_new_from_rest_launch_direction():
    """AbstractMinecart.getRedstoneDirection: conductor on one side pushes AWAY from it,
    +0.2 initial impulse.  Only EAST_WEST / NORTH_SOUTH are handled."""
    # conductor to the WEST -> launch EAST
    w = flat_powered()
    w.set_conductor(-1, 70, 0)
    c = N.Minecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0, 0, 0))
    c.tick()
    approx(c.vel.x, 0.2, 1e-12, "east launch")
    assert c.pos.x > 0.5

    # conductor to the EAST -> launch WEST
    w = flat_powered()
    w.set_conductor(6, 70, 0)
    c = N.Minecart(w, 0.4, V3(5.5, 70.5, 0.5), V3(0, 0, 0))
    c.tick()
    approx(c.vel.x, -0.2, 1e-12, "west launch")
    assert c.pos.x < 5.5

    # NORTH_SOUTH: conductor to the NORTH -> launch SOUTH (+z)
    w = World()
    for z in range(-2, 40):
        w.set_rail(0, 70, z, NS, powered=True)
    w.set_conductor(0, 70, -1)
    c = N.Minecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0, 0, 0))
    c.tick()
    approx(c.vel.z, 0.2, 1e-12, "south launch")


@test
def t20_new_redstone_direction_is_zero_on_slopes_and_curves():
    """REGRESSION: the pre-audit sim also matched ASCENDING_*/curves here.  Vanilla
    compares `shape == RailShape.EAST_WEST` / `NORTH_SOUTH` exactly."""
    w = World()
    w.set_rail(5, 70, 0, AE, powered=True)
    w.set_conductor(4, 70, 0)
    w.set_conductor(6, 70, 0)
    c = N.Minecart(w, 0.4, V3(5.5, 70.6, 0.5), V3(0, 0, 0))
    assert c.get_redstone_direction(V3(5, 70, 0)).length_sq() == 0.0
    w2 = World()
    w2.set_rail(5, 70, 0, SE, powered=True)
    w2.set_conductor(4, 70, 0)
    c2 = N.Minecart(w2, 0.4, V3(5.5, 70.6, 0.5), V3(0, 0, 0))
    assert c2.get_redstone_direction(V3(5, 70, 0)).length_sq() == 0.0


@test
def t21_new_boost_slope_and_halt_apply_at_most_once_per_tick():
    """TrackIteration.hasBoosted / hasHalted / hasGainedSlopeSpeed are per-TICK flags,
    so a cart crossing 10 powered rails in one tick still only gets ONE +0.06."""
    w = flat_powered()
    c = N.Minecart(w, 100.0, V3(0.5, 70.5, 0.5), V3(5.0, 0, 0))
    c.tick()
    approx(c.vel.horizontal_length(), 5.0 * 0.975 + 0.06, 1e-9, "one boost only")
    assert c.max_iterations >= 5, "expected several stepAlongTrack iterations"


@test
def t22_new_terminal_velocity_is_boost_over_friction():
    """THE speed ceiling that actually matters: 0.06 boost/tick vs (1-slowdown)*v.
    empty  -> 0.06/0.025 = 2.4 blocks/tick
    ridden -> 0.06/0.003 = 20  blocks/tick (asymptotic)
    Powered-rail DENSITY does not help, because the boost is once per tick."""
    w = flat_powered(n=4000)
    c = N.Minecart(w, 1000.0, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    for _ in range(600):
        c.tick()
    approx(c.vel.horizontal_length(), 2.4, 1e-6, "empty terminal velocity")

    w = flat_powered(n=20000)
    c = N.Minecart(w, 1000.0, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0), rider=True)
    for _ in range(400):
        c.tick()
    assert 8.0 < c.vel.horizontal_length() < 20.0, c.vel.horizontal_length()


@test
def t23_new_gamerule_ceiling():
    """NewMinecartBehavior.getMaxSpeed = gamerule / 20.  Gamerule range is 1..1000,
    so vanilla can already ask for 0.05 .. 50.0 blocks/tick without any mod."""
    approx(8 / 20.0, 0.4, 0, "default gamerule 8")
    approx(1000 / 20.0, 50.0, 0, "max gamerule 1000")
    w = ascending_track(slope_x=20, powered=True, length=400)
    c = N.Minecart(w, 50.0, V3(0.5, 70.5, 0.5), V3(50.0, 0, 0))
    run(c, 40, stop_x=100)
    assert not c.derailed and c.pos.y > 71.0


@test
def t24_new_rest_at_v_shape():
    """A slow cart arriving at the bottom of a V (descending slope meeting an ascending
    one) is parked by restAtVShape."""
    w = World()
    # descending east:  AW at (10,69) then ascending east again: AS-style V using AE at (11,69)
    for x in range(-2, 10):
        w.set_rail(x, 70, 0, EW, powered=None)
    w.set_rail(10, 69, 0, AW, powered=None)     # high edge west  -> goes down to the east
    w.set_rail(11, 69, 0, AE, powered=None)     # low edge west   -> goes up to the east
    for x in range(12, 40):
        w.set_rail(x, 70, 0, EW, powered=None)
    c = N.Minecart(w, 0.4, V3(10.2, 70.0, 0.5), V3(0.02, 0, 0))
    for _ in range(2000):
        assert c.tick() is None
        if c.vel.horizontal_length() == 0.0:
            break
    assert c.vel.horizontal_length() == 0.0, "cart never came to rest in the V"
    assert 10.0 <= c.pos.x <= 12.0, "rested at x=%.3f" % c.pos.x
    assert not c.derailed
    # restAtVShape only fires on the tick the cart CROSSES into the opposing slope and
    # only while |v| < sqrt(0.005) = 0.0707 b/t; a faster cart keeps oscillating.


@test
def t25_new_nan_path_is_reproduced_not_papered_over():
    """Deliberate deviation removed: stepAlongTrack now performs vanilla's
    movement.length()/towardsOut.horizontalDistance() division verbatim.  Verify the
    Infinity/NaN semantics of the helper, and that the counter exists and stays 0 on
    every well-formed track we test."""
    assert math.isinf(N._jdiv(1.0, 0.0))
    assert math.isnan(N._jdiv(0.0, 0.0))
    assert math.isnan(N._jmul(0.0, float("inf")))
    w = ascending_track(slope_x=20, powered=True)
    c = N.Minecart(w, 8.0, V3(0.5, 70.5, 0.5), V3(8.0, 0, 0))
    run(c, 100, stop_x=60)
    assert c.nan_path_hits == 0


@test
def t26_new_solid_block_stops_the_cart_but_slope_support_is_ignored():
    """MinecartCollisionContext ignores the block below the rail and, on a slope, the
    block in the ascending direction -- which is exactly the support block under the
    next rail up.  A wall NOT in that ignore set does stop the cart."""
    # slope with a full stone staircase underneath: must still climb
    w = ascending_track(slope_x=20, y=70, powered=True, length=60)
    for x in range(-2, 21):
        w.set_solid(x, 69, 0)
    for x in range(21, 80):
        w.set_solid(x, 70, 0)
    w.set_rail(20, 70, 0, AE, powered=True)   # re-place: set_solid may have overwritten
    for x in range(21, 80):
        w.set_rail(x, 71, 0, EW, powered=True)
    for x in range(-2, 20):
        w.set_rail(x, 70, 0, EW, powered=True)
    for x in range(-2, 20):
        w.set_solid(x, 69, 0) if False else None
    c = N.Minecart(w, 2.0, V3(0.5, 70.5, 0.5), V3(2.0, 0, 0))
    run(c, 120, stop_x=50)
    assert not c.derailed, "cart caught on its own slope support"
    approx(c.pos.y, 71.1, 1e-9, "top Y with supports present")

    # a genuine wall in front of a flat rail stops it
    w = flat_powered(n=40)
    w.set_solid(10, 70, 0)
    c = N.Minecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    for _ in range(200):
        c.tick()
    assert c.pos.x < 10.0, "cart drove through a solid block (x=%.3f)" % c.pos.x


# ================================================================== CLASSIC
@test
def t30_classic_max_speed_is_hardcoded_04():
    cc = C.ClassicMinecart(World())
    approx(cc.getMaxSpeed(), 0.4, 0, "classic max speed")
    approx(C.MAX_SPEED_IN_WATER, 0.2, 0, "classic water max speed")


@test
def t31_classic_vanilla_flat_moves_exactly_04_per_tick():
    """moveAlongTrack clamps the MOVE (not the stored velocity) to +/-getMaxSpeed."""
    w = flat_powered()
    c = C.ClassicMinecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    prev = c.pos.x
    for _ in range(30):
        c.tick()
        approx(c.pos.x - prev, 0.4, 1e-9, "classic dx/tick")
        prev = c.pos.x
    approx(c.pos.y, 70.0625, 1e-9, "classic rail Y (1/16 block)")
    assert not c.derailed


@test
def t32_classic_stored_velocity_exceeds_the_move_clamp():
    """0.96*v + 0.06 -> fixed point 1.5, while the cart still only moves 0.4/tick.
    This is why getKnownMovement re-clamps to +/-0.4."""
    w = flat_powered()
    c = C.ClassicMinecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    for _ in range(400):
        c.tick()
    assert c.vel.horizontal_length() > 1.4, c.vel


@test
def t33_classic_climbs_a_slope_at_vanilla_speed():
    w = ascending_track(slope_x=20, y=70, powered=True, length=120)
    c = C.ClassicMinecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    for _ in range(400):
        assert c.tick() is None
        assert not c.derailed, "classic derailed at 0.4 b/t (pos %s)" % c.pos
        if c.pos.x > 40:
            break
    approx(c.pos.y, 71.0625, 1e-9, "classic top Y")
    assert c.on_rails


@test
def t34_classic_is_safe_at_or_below_1_0_bt_on_slopes():
    """Exhaustive phase sweep: the +/-1 floor test in moveAlongTrack can only be skipped
    when the cart advances 2+ block boundaries in one tick, i.e. at > 1.0 blocks/tick."""
    for speed in (0.4, 0.7, 0.9, 1.0):
        for i in range(20):
            w = ascending_track(slope_x=20, y=70, powered=True, length=200)
            c = C.ClassicMinecart(w, speed, V3(0.5 + i / 20.0, 70.5, 0.5), V3(speed, 0, 0))
            for _ in range(400):
                assert c.tick() is None
                assert not c.derailed, "classic derailed at %.2f b/t phase %d" % (speed, i)
                if c.pos.x > 60:
                    break
            approx(c.pos.y, 71.0625, 1e-9, "classic top Y %.2f/%d" % (speed, i))


@test
def t35_classic_derails_above_1_bt_on_slopes():
    """CLAIM C2.  It is PHASE DEPENDENT, not universal -- so assert that a derail exists
    at 2.0 b/t over a phase sweep, and record the rate."""
    for speed in (1.2, 2.0):
        derails = 0
        total = 40
        for i in range(total):
            w = ascending_track(slope_x=20, y=70, powered=True, length=200)
            c = C.ClassicMinecart(w, speed, V3(0.5 + i / float(total), 70.5, 0.5), V3(speed, 0, 0))
            for _ in range(400):
                if c.tick() is not None:
                    derails += 1
                    break
                if c.derailed:
                    derails += 1
                    break
                if c.pos.x > 60:
                    break
        assert derails > 0, "expected classic derails at %.1f b/t, got none" % speed
    # and at 2.0 it should be a large fraction
    assert derails >= total // 8, "only %d/%d derails at 2.0 b/t" % (derails, total)


@test
def t36_classic_inflates_velocity_when_crossing_two_blocks():
    """setDeltaMovement(otherPow*(xn - pos.getX()), ...) -- the multiplier is the BLOCK
    DELTA, so crossing 2 blocks in a tick doubles the stored speed."""
    w = flat_powered(n=400)
    c = C.ClassicMinecart(w, 1.4, V3(0.5, 70.5, 0.5), V3(1.4, 0, 0))
    for _ in range(40):
        c.tick()
    assert c.velocity_inflations > 0, "never crossed 2 blocks in a tick"
    assert c.max_block_jump >= 2


@test
def t37_classic_onrail_movement_is_hard_capped_at_2_bt():
    """pow = Math.min(2.0, movement.horizontalDistance()) is HARDCODED, so no
    getMaxSpeed hook can push a classic cart past 2.0 blocks/tick while on rails."""
    w = flat_powered(n=4000)
    c = C.ClassicMinecart(w, 100.0, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    prev = c.pos.x
    worst = 0.0
    for _ in range(200):
        c.tick()
        worst = max(worst, c.pos.x - prev)
        prev = c.pos.x
    approx(worst, 2.0, 1e-9, "classic on-rail speed cap")


@test
def t38_classic_from_rest_launch_direction():
    w = flat_powered()
    w.set_conductor(-1, 70, 0)
    c = C.ClassicMinecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0, 0, 0))
    c.tick()
    approx(c.vel.x, 0.02, 1e-12, "classic east launch impulse")
    for _ in range(20):
        c.tick()
    assert c.pos.x > 0.5 and c.vel.x > 0


@test
def t39_classic_halt_rail_stops_the_cart():
    w = World()
    for x in range(-2, 6):
        w.set_rail(x, 70, 0, EW, powered=None)
    for x in range(6, 60):
        w.set_rail(x, 70, 0, EW, powered=False)
    c = C.ClassicMinecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    for _ in range(200):
        assert c.tick() is None
    approx(c.vel.horizontal_length(), 0.0, 1e-12, "classic halted")
    assert not c.derailed


@test
def t40_classic_descends_and_staircases_at_vanilla_speed():
    w = descending_track(slope_x=20, y=71, powered=True, length=120)
    c = C.ClassicMinecart(w, 0.4, V3(0.5, 71.5, 0.5), V3(0.4, 0, 0))
    for _ in range(400):
        assert c.tick() is None
        assert not c.derailed
        if c.pos.x > 40:
            break
    approx(c.pos.y, 70.0625, 1e-9, "classic bottom Y")

    w = staircase(start_x=20, y=70, steps=3, powered=True, length=120)
    c = C.ClassicMinecart(w, 0.4, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    for _ in range(500):
        assert c.tick() is None
        assert not c.derailed
        if c.pos.x > 40:
            break
    approx(c.pos.y, 73.0625, 1e-9, "classic staircase top Y")


@test
def t41_classic_getPos_matches_the_decompiled_formula():
    w = World()
    w.set_rail(5, 70, 0, AE, powered=None)
    c = C.ClassicMinecart(w)
    # AE: e0=(-1,-1,0) e1=(1,0,0);  y0 = 70+0.0625-0.5, y1 = 70+0.0625, yD = +1
    # progress = x - 5 ; y = y0 + yD*progress + 0.5  (because yD > 0)
    for px in (5.0, 5.25, 5.5, 5.75):
        p = c.get_pos(px, 70.5, 0.5)
        expect_y = (70 + 0.0625 - 0.5) + 1.0 * (px - 5) + 0.5
        approx(p.y, expect_y, 1e-12, "getPos y at x=%.2f" % px)
    assert c.get_pos(99.5, 70.5, 0.5) is None


# ================================================================== C1/C2/C3
@test
def t50_claim_C1_new_handles_2_and_8_bt():
    """CONFIRMED (see t12/t13)."""
    w = ascending_track(slope_x=20, powered=True, length=400)
    for speed in (2.0, 8.0):
        c = N.Minecart(w, speed, V3(0.5, 70.5, 0.5), V3(speed, 0, 0))
        run(c, 200, stop_x=80)
        assert not c.derailed and abs(c.pos.y - 71.1) < 1e-9


@test
def t51_claim_C2_amended():
    """Claim C2 said classic 'breaks above ~1 block/tick'.  True, but:
       - the threshold is exactly 1.0 blocks/tick (below that, a tick can never skip a
         block boundary), and above it the failure is PHASE DEPENDENT, not certain;
       - the classic on-rail move is hard-capped at 2.0 b/t anyway;
       - the velocity inflation is real and confirmed by t36."""
    ok_at_1 = True
    for i in range(20):
        w = ascending_track(slope_x=20, powered=True, length=200)
        c = C.ClassicMinecart(w, 1.0, V3(0.5 + i / 20.0, 70.5, 0.5), V3(1.0, 0, 0))
        for _ in range(400):
            if c.tick() is not None or c.derailed:
                ok_at_1 = False
                break
            if c.pos.x > 60:
                break
    assert ok_at_1, "classic failed at exactly 1.0 b/t"


@test
def t52_claim_C3_amended_terminal_velocity_blocks_8bt():
    """Claim C3 said a 20x rail (8.0 b/t) 'is viable with the new behavior'.
    The COLLISION/TRACK code is viable (t12/t13/t23).  The PROPULSION is not:
    with vanilla powered rails an EMPTY cart cannot exceed 2.4 blocks/tick no matter
    how many boosters you place, because the boost is applied once per tick."""
    w = flat_powered(n=4000)
    c = N.Minecart(w, 8.0, V3(0.5, 70.5, 0.5), V3(0.4, 0, 0))
    for _ in range(1000):
        c.tick()
    assert c.vel.horizontal_length() < 2.41, c.vel.horizontal_length()
    # required boost to hold 8.0 b/t empty:
    approx(8.0 * (1 - 0.975), 0.2, 1e-12, "boost needed for 8 b/t")


# ================================================================== runner
def main():
    failed = []
    for fn in _results:
        try:
            fn()
            print("PASS  %s" % fn.__name__)
        except Exception:
            failed.append(fn.__name__)
            print("FAIL  %s" % fn.__name__)
            traceback.print_exc()
    print("\n%d/%d passed" % (len(_results) - len(failed), len(_results)))
    if failed:
        print("failures: %s" % ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
