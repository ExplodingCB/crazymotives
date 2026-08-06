#!/usr/bin/env python3
"""
minecart_sim_classic.py -- Minecraft 26.2 OldMinecartBehavior (the DEFAULT in 26.2
worlds; NewMinecartBehavior only runs with the `minecart_improvements` feature flag).

Faithful port of OldMinecartBehavior.tick / moveAlongTrack / getPos / getPosOffs and
the non-experimental branches of AbstractMinecart (getCurrentBlockPosOrRailBelow,
comeOffTrack, applyNaturalSlowdown, move).

Verified constants:
  OldMinecartBehavior.getMaxSpeed()      = 0.2 in water else 0.4      <- HARDCODED,
        it ignores the maxMinecartSpeed gamerule entirely.
  OldMinecartBehavior.getSlowdownFactor()= 0.997 ridden / 0.96 empty
  moveAlongTrack:  pow = Math.min(2.0, movement.horizontalDistance())  <- HARDCODED 2.0
        cap on the *rail-aligned* speed, independent of any max-speed hook.
  getKnownMovement clamps x/z to +/-0.4 (hardcoded) for anything that reads the
        cart's movement (e.g. passengers) -- another hardcoded 0.4.
  slideSpeed = 0.0078125 (fixed, NOT proportional to speed like the new behavior)
  $SwitchMap: 1=ASCENDING_EAST 2=ASCENDING_WEST 3=ASCENDING_NORTH 4=ASCENDING_SOUTH
        (read from OldMinecartBehavior$1 bytecode)

Reuses World / V3 / exits from minecart_sim.py.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from minecart_sim import (V3, ZERO, World, exits, is_slope, _floor,
                          NS, EW, AE, AW, AN, AS, SE, SW, NW, NE,
                          SLOPES, CURVES, slope_case, GRAVITY, GRAVITY_IN_WATER)

ABSOLUTE_MAX_SPEED = 0.4
MAX_SPEED_IN_WATER = 0.2


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


class ClassicMinecart:
    """AbstractMinecart + OldMinecartBehavior.

    max_speed: what AbstractMinecart.getMaxSpeed(level) returns.  In vanilla this is
    OldMinecartBehavior.getMaxSpeed() = 0.4 (0.2 in water) and NOTHING else -- the
    maxMinecartSpeed gamerule is gated behind the minecart_improvements feature flag
    and is not consulted by the old behavior.  Overriding it here models a mixin on
    the entity method.
    """

    def __init__(self, world, max_speed=ABSOLUTE_MAX_SPEED, start=None, velocity=None,
                 rider=False, in_water=False):
        self.world = world
        self.max_speed = max_speed
        self.rider = rider
        self.in_water = in_water
        self.pos = start if start is not None else V3(0.5, 70.5, 0.5)
        self.vel = velocity if velocity is not None else ZERO
        self.on_rails = False
        self.derailed = False
        self.alive = True
        self.on_ground = False
        self.xo = self.pos.x
        self.yo = self.pos.y
        self.zo = self.pos.z
        # diagnostics
        self.skipped_slope_yadjust = 0   # times the +/-1 floor test failed on a slope block
        self.velocity_inflations = 0     # times the xn/zn renormalisation crossed >1 block
        self.max_block_jump = 0          # largest |xn - pos.x| seen in that renormalisation

    # ---------------- entity plumbing ----------------
    def getMaxSpeed(self):
        return self.max_speed

    def get_slowdown_factor(self):
        return 0.997 if self.rider else 0.96

    def apply_gravity(self):
        g = GRAVITY_IN_WATER if self.in_water else GRAVITY
        self.vel = self.vel.add(0.0, -g, 0.0)

    def apply_natural_slowdown(self, m):
        f = self.get_slowdown_factor()
        m = m.multiply(f, 0.0, f)
        if self.in_water:
            m = m.scale(0.95)
        return m

    def get_current_block_pos_or_rail_below(self):
        """Non-experimental branch of AbstractMinecart.getCurrentBlockPosOrRailBelow."""
        xt, yt, zt = _floor(self.pos.x), _floor(self.pos.y), _floor(self.pos.z)
        if self.world.is_rail(V3(xt, yt - 1, zt)):
            yt -= 1
        return V3(xt, yt, zt)

    def move(self, delta):
        """AbstractMinecart.move non-experimental branch: super.move + applyEffectsFromBlocks.
        No block collision modelled (see SIM_AUDIT.md)."""
        self.pos = self.pos + delta

    def set_pos(self, x, y, z):
        self.pos = V3(x, y, z)

    # ---------------- getPos / getPosOffs ----------------
    def get_pos(self, x, y, z):
        xt, yt, zt = _floor(x), _floor(y), _floor(z)
        if self.world.is_rail(V3(xt, yt - 1, zt)):
            yt -= 1
        if not self.world.is_rail(V3(xt, yt, zt)):
            return None
        shape = self.world.shape(V3(xt, yt, zt))
        e0, e1 = exits(shape)
        x0 = xt + 0.5 + e0.x * 0.5
        y0 = yt + 0.0625 + e0.y * 0.5
        z0 = zt + 0.5 + e0.z * 0.5
        x1 = xt + 0.5 + e1.x * 0.5
        y1 = yt + 0.0625 + e1.y * 0.5
        z1 = zt + 0.5 + e1.z * 0.5
        xD = x1 - x0
        yD = (y1 - y0) * 2.0
        zD = z1 - z0
        if xD == 0.0:
            progress = z - zt
        elif zD == 0.0:
            progress = x - xt
        else:
            progress = ((x - x0) * xD + (z - z0) * zD) * 2.0
        x = x0 + xD * progress
        y = y0 + yD * progress
        z = z0 + zD * progress
        if yD < 0.0:
            y += 1.0
        elif yD > 0.0:
            y += 0.5
        return V3(x, y, z)

    def get_pos_offs(self, x, y, z, offs):
        xt, yt, zt = _floor(x), _floor(y), _floor(z)
        if self.world.is_rail(V3(xt, yt - 1, zt)):
            yt -= 1
        if not self.world.is_rail(V3(xt, yt, zt)):
            return None
        shape = self.world.shape(V3(xt, yt, zt))
        y = float(yt)
        if is_slope(shape):
            y = yt + 1
        e0, e1 = exits(shape)
        xD = e1.x - e0.x
        zD = e1.z - e0.z
        dd = math.sqrt(xD * xD + zD * zD)
        xD /= dd
        zD /= dd
        x += xD * offs
        z += zD * offs
        if e0.y != 0 and _floor(x) - xt == e0.x and _floor(z) - zt == e0.z:
            y += e0.y
        elif e1.y != 0 and _floor(x) - xt == e1.x and _floor(z) - zt == e1.z:
            y += e1.y
        return self.get_pos(x, y, z)

    # ---------------- comeOffTrack ----------------
    def come_off_track(self):
        max_speed = self.getMaxSpeed()
        m = self.vel
        self.vel = V3(_clamp(m.x, -max_speed, max_speed), m.y,
                      _clamp(m.z, -max_speed, max_speed))
        if self.on_ground:
            self.vel = self.vel.scale(0.5)
        self.move(self.vel)
        if not self.on_ground:
            self.vel = self.vel.scale(0.95)

    # ---------------- moveAlongTrack ----------------
    def move_along_track(self, trace=False):
        pos = self.get_current_block_pos_or_rail_below()
        px, py, pz = _floor(pos.x), _floor(pos.y), _floor(pos.z)
        state = self.world.state(pos)
        x, y, z = self.pos.x, self.pos.y, self.pos.z
        old_pos = self.get_pos(x, y, z)
        y = float(py)
        power_track = False
        halt_track = False
        if state[1] is not None:                    # POWERED_RAIL
            power_track = bool(state[1])
            halt_track = not power_track
        slide_speed = 0.0078125
        if self.in_water:
            slide_speed *= 0.2
        movement = self.vel
        shape = state[0]
        c = slope_case(shape)
        if c == 1:
            self.vel = movement.add(-slide_speed, 0.0, 0.0); y += 1.0
        elif c == 2:
            self.vel = movement.add(slide_speed, 0.0, 0.0); y += 1.0
        elif c == 3:
            self.vel = movement.add(0.0, 0.0, slide_speed); y += 1.0
        elif c == 4:
            self.vel = movement.add(0.0, 0.0, -slide_speed); y += 1.0
        movement = self.vel
        e0, e1 = exits(shape)
        xD = e1.x - e0.x
        zD = e1.z - e0.z
        length = math.sqrt(xD * xD + zD * zD)
        flip = movement.x * xD + movement.z * zD
        if flip < 0.0:
            xD = -xD
            zD = -zD
        pow_ = min(2.0, movement.horizontal_length())      # HARDCODED 2.0 cap
        movement = V3(pow_ * xD / length, movement.y, pow_ * zD / length)
        self.vel = movement

        # calculatePlayerInputSpeed equivalent: needs a ServerPlayer with move intent.
        # Not modelled -> haltTrack unchanged.

        if halt_track:
            if self.vel.horizontal_length() < 0.03:
                self.vel = ZERO
            else:
                self.vel = self.vel.multiply(0.5, 0.0, 0.5)

        x0 = px + 0.5 + e0.x * 0.5
        z0 = pz + 0.5 + e0.z * 0.5
        x1 = px + 0.5 + e1.x * 0.5
        z1 = pz + 0.5 + e1.z * 0.5
        xD = x1 - x0
        zD = z1 - z0
        if xD == 0.0:
            progress = z - pz
        elif zD == 0.0:
            progress = x - px
        else:
            progress = ((x - x0) * xD + (z - z0) * zD) * 2.0
        x = x0 + xD * progress
        z = z0 + zD * progress
        self.set_pos(x, y, z)

        scale = 0.75 if self.rider else 1.0
        max_speed = self.getMaxSpeed()
        movement = self.vel
        self.move(V3(_clamp(scale * movement.x, -max_speed, max_speed), 0.0,
                     _clamp(scale * movement.z, -max_speed, max_speed)))

        # ---- the slope height adjust.  ONLY fires when the cart landed exactly one
        # ---- block away in the exit direction.  A cart that crosses >1 block in a tick
        # ---- (or 0 blocks) silently skips it.
        adjusted = False
        if e0.y != 0 and _floor(self.pos.x) - px == e0.x and _floor(self.pos.z) - pz == e0.z:
            self.set_pos(self.pos.x, self.pos.y + e0.y, self.pos.z)
            adjusted = True
        elif e1.y != 0 and _floor(self.pos.x) - px == e1.x and _floor(self.pos.z) - pz == e1.z:
            self.set_pos(self.pos.x, self.pos.y + e1.y, self.pos.z)
            adjusted = True
        if is_slope(shape) and not adjusted:
            self.skipped_slope_yadjust += 1

        self.vel = self.apply_natural_slowdown(self.vel)
        new_pos = self.get_pos(self.pos.x, self.pos.y, self.pos.z)
        if new_pos is not None and old_pos is not None:
            speed = (old_pos.y - new_pos.y) * 0.05
            v = self.vel
            other_pow = v.horizontal_length()
            if other_pow > 0.0:
                self.vel = v.multiply((other_pow + speed) / other_pow, 1.0,
                                      (other_pow + speed) / other_pow)
            self.set_pos(self.pos.x, new_pos.y, self.pos.z)

        xn = _floor(self.pos.x)
        zn = _floor(self.pos.z)
        if xn != px or zn != pz:
            v = self.vel
            other_pow = v.horizontal_length()
            jump = max(abs(xn - px), abs(zn - pz))
            self.max_block_jump = max(self.max_block_jump, jump)
            if jump > 1:
                self.velocity_inflations += 1
            self.vel = V3(other_pow * (xn - px), v.y, other_pow * (zn - pz))

        if power_track:
            v = self.vel
            speed_length = v.horizontal_length()
            if speed_length > 0.01:
                self.vel = v.add(v.x / speed_length * 0.06, 0.0, v.z / speed_length * 0.06)
            else:
                dx, dz = v.x, v.z
                if shape == EW:
                    if self.world.is_conductor(V3(px - 1, py, pz)):
                        dx = 0.02
                    elif self.world.is_conductor(V3(px + 1, py, pz)):
                        dx = -0.02
                elif shape == NS:
                    if self.world.is_conductor(V3(px, py, pz - 1)):
                        dz = 0.02
                    elif self.world.is_conductor(V3(px, py, pz + 1)):
                        dz = -0.02
                else:
                    return
                self.vel = V3(dx, v.y, dz)

    # ---------------- tick ----------------
    def tick(self, trace=False):
        self.xo, self.yo, self.zo = self.pos.x, self.pos.y, self.pos.z
        self.apply_gravity()
        pos = self.get_current_block_pos_or_rail_below()
        state = self.world.state(pos)
        on_rails = state is not None and state[0] is not None
        if self.on_rails and not on_rails:
            self.derailed = True
        self.on_rails = on_rails
        if on_rails:
            self.move_along_track(trace=trace)
        else:
            self.come_off_track()
        if trace:
            print("   pos=%s v=%s rails=%s" % (self.pos, self.vel, self.on_rails))
        if not self.pos.is_finite():
            return "NaN"
        return None


def build_track():
    """Same demo track as minecart_sim.build_track()."""
    w = World()
    for x in range(0, 5):
        w.set_rail(x, 70, 0, EW, powered=True)
    w.set_rail(5, 70, 0, AE, powered=True)
    for x in range(6, 16):
        w.set_rail(x, 71, 0, EW, powered=True)
    w.set_conductor(-1, 70, 0)
    return w


if __name__ == "__main__":
    for name, speed in [("vanilla 0.4", 0.4), ("hooked entity max 2.0", 2.0),
                        ("hooked entity max 8.0", 8.0)]:
        w = build_track()
        c = ClassicMinecart(w, speed, V3(0.5, 70.5, 0.5), V3(speed, 0, 0))
        print("--- CLASSIC %s ---" % name)
        for t in range(25):
            r = c.tick()
            print("t=%2d pos=(%.3f,%.3f,%.3f) v=(%.3f,%.3f,%.3f) rails=%s%s"
                  % (t + 1, c.pos.x, c.pos.y, c.pos.z, c.vel.x, c.vel.y, c.vel.z,
                     c.on_rails, "  <-- " + r if r else ""))
            if r or c.pos.x > 14 or (c.derailed and t > 2):
                break
        print("   derailed=%s skipped_slope_yadjust=%d inflations=%d maxjump=%d\n"
              % (c.derailed, c.skipped_slope_yadjust, c.velocity_inflations, c.max_block_jump))
