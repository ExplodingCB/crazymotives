#!/usr/bin/env python3
"""
Minecart movement simulation for Minecraft 26.2 (NewMinecartBehavior / "Minecart Improvements").

Faithful port of the decompiled 26.2 classes (see /tmp/mcdec/net/minecraft/world/entity/vehicle/minecart/):
- NewMinecartBehavior.moveAlongTrack / calculateTrackSpeed / stepAlongTrack / adjustToRails
- AbstractMinecart.getCurrentBlockPosOrRailBelow / exits / comeOffTrack / applyNaturalSlowdown

Use to verify that a cart climbs slopes cleanly at a given max speed (blocks/tick),
and to test behaviour changes before writing Java code.

Findings so far (from this sim + source analysis):
- NEW behavior (minecart_improvements flag): handles 2.0 blocks/tick (and higher) on slopes cleanly.
- OLD behavior (default in 26.2 worlds! level.dat shows minecart_improvements DISABLED):
  * per-tick movement > ~1 block breaks slope handling -> cart derails at slope tops
    (the y-adjust only fires when floor(x)-pos.x == +/-1),
  * the block-crossing normalization `setDeltaMovement(otherPow * (xn - pos.x))`
    inflates stored velocity when crossing 2+ blocks/tick.
  -> the 5x golden cart (2.0/tick) derails on slopes with the OLD behavior.
"""
import math

class V3:
    __slots__ = ("x","y","z")
    def __init__(self, x=0.0, y=0.0, z=0.0): self.x, self.y, self.z = float(x), float(y), float(z)
    def __add__(self, o): return V3(self.x+o.x, self.y+o.y, self.z+o.z)
    def __sub__(self, o): return V3(self.x-o.x, self.y-o.y, self.z-o.z)
    def __mul__(self, s):
        if isinstance(s, V3): return V3(self.x*s.x, self.y*s.y, self.z*s.z)
        return V3(self.x*s, self.y*s, self.z*s)
    def dot(self, o): return self.x*o.x + self.y*o.y + self.z*o.z
    def length(self): return math.sqrt(self.x*self.x + self.y*self.y + self.z*self.z)
    def length_sq(self): return self.x*self.x + self.y*self.y + self.z*self.z
    def horizontal(self): return V3(self.x, 0.0, self.z)
    def horizontal_length(self): return math.hypot(self.x, self.z)
    def normalize(self):
        d = self.length()
        return V3(0,0,0) if d < 1e-4 else V3(self.x/d, self.y/d, self.z/d)
    def scale(self, s): return V3(self.x*s, self.y*s, self.z*s)
    def distance_to(self, o): return (self - o).length()
    def distance_to_sq(self, o): return (self - o).length_sq()
    def __repr__(self): return f"({self.x:.3f},{self.y:.3f},{self.z:.3f})"

ZERO = V3(0,0,0)
SQRT2 = math.sqrt(2.0)

NS, EW, AE, AW, AN, AS = "NS","EW","AE","AW","AN","AS"
SLOPES = {AE, AW, AN, AS}

def exits(shape):
    return {
        NS: (V3(0,0,-1), V3(0,0,1)),
        EW: (V3(-1,0,0), V3(1,0,0)),
        AE: (V3(-1,-1,0), V3(1,0,0)),
        AW: (V3(-1,0,0), V3(1,-1,0)),
        AN: (V3(0,0,-1), V3(0,-1,1)),
        AS: (V3(0,-1,-1), V3(0,0,1)),
    }[shape]

def slope_case(shape): return {AE:1, AW:2, AN:3, AS:4}.get(shape, 0)

def is_decending(movement, shape):
    c = slope_case(shape)
    if c == 1: return movement.x < 0.0
    if c == 2: return movement.x > 0.0
    if c == 3: return movement.z > 0.0
    if c == 4: return movement.z < 0.0
    return False

class World:
    """blocks[(x,y,z)] = (shape or None, powered or None, conductor bool)"""
    def __init__(self): self.blocks = {}
    def set_rail(self, x, y, z, shape, powered=True): self.blocks[(x,y,z)] = (shape, powered, False)
    def set_conductor(self, x, y, z): self.blocks[(x,y,z)] = (None, None, True)
    def state(self, pos): return self.blocks.get((int(pos.x), int(pos.y), int(pos.z)))
    def is_rail(self, pos): b = self.state(pos); return b is not None and b[0] is not None
    def shape(self, pos): return self.state(pos)[0]
    def is_conductor(self, pos): b = self.state(pos); return b is not None and b[2]

class Minecart:
    def __init__(self, world, max_speed, start, velocity, rider=False):
        self.world = world
        self.max_speed = max_speed
        self.slowdown = 0.997 if rider else 0.975
        self.pos = start; self.vel = velocity
        self.on_rails = False; self.first_tick = True; self.alive = True

    def getMaxSpeed(self): return self.max_speed

    def get_current_block_pos_or_rail_below(self):
        xt, yt, zt = int(math.floor(self.pos.x)), int(math.floor(self.pos.y)), int(math.floor(self.pos.z))
        y = self.pos.y - 0.1 - 1e-5
        if self.world.is_rail(V3(int(math.floor(self.pos.x)), int(math.floor(y)), int(math.floor(self.pos.z)))):
            yt = int(math.floor(y))
        return V3(xt, yt, zt)

    def apply_gravity(self): self.vel = V3(self.vel.x, self.vel.y - 0.04, self.vel.z)
    def move(self, delta): self.pos = self.pos + delta

    def adjust_to_rails(self, target, instant):
        if not self.world.is_rail(target): return
        shape = self.world.shape(target)
        exit0, exit1 = exits(shape)
        e0 = V3(exit0.x*0.5, exit0.y*0.5, exit0.z*0.5); e1 = V3(exit1.x*0.5, exit1.y*0.5, exit1.z*0.5)
        h_out = V3(e0.x, 0, e0.z); h_in = V3(e1.x, 0, e1.z)
        if (self.vel.length() > 1e-5 and self.vel.dot(h_out) < self.vel.dot(h_in)) or is_decending(h_in, shape):
            h_out, h_in = h_in, h_out
        prev = self.pos
        in_corner = exit0.x != exit1.x and exit0.z != exit1.z
        if in_corner:
            f01 = exit1 - exit0; f0p = prev - (V3(target.x+0.5, target.y, target.z+0.5) + exit0)
            travel = f01 * (f01.dot(f0p) / f01.dot(f01))
            tpos = V3(target.x+0.5, target.y, target.z+0.5) + exit0 + travel
        else:
            z_snap = (exit0 - exit1).x != 0.0; x_snap = (exit0 - exit1).z != 0.0
            tpos = V3(target.x+0.5 if x_snap else prev.x, float(target.y), target.z+0.5 if z_snap else prev.z)
        self.pos = prev + (tpos - prev)
        if exit0.y != exit1.y:
            in_pos = V3(target.x+0.5, target.y, target.z+0.5) + V3(h_in.x, 0, h_in.z)
            self.pos = self.pos + V3(0, in_pos.distance_to(self.pos) + 0.1, 0)
        else:
            self.pos = self.pos + V3(0, 0.1, 0)

    def calculate_slope_speed(self, delta, shape):
        slide = max(0.0078125, delta.horizontal_length() * 0.02)
        c = slope_case(shape)
        if c == 1: return delta + V3(-slide, 0, 0)
        if c == 2: return delta + V3(slide, 0, 0)
        if c == 3: return delta + V3(0, 0, slide)
        if c == 4: return delta + V3(0, 0, -slide)
        return delta

    def calculate_halt(self, delta, state_pos):
        b = self.world.state(state_pos)
        if not (b and b[0] is not None): return delta
        if b[1] is False:
            if delta.length() < 0.03: return ZERO
            return delta * 0.5
        return delta

    def get_redstone_direction(self, pos):
        b = self.world.state(pos)
        if not (b and b[0] in (EW, NS, AE, AW, AN, AS) and b[1]): return ZERO
        shape = b[0]
        if shape in (EW, AE, AW):
            if self.world.is_conductor(pos + V3(-1,0,0)): return V3(1,0,0)
            if self.world.is_conductor(pos + V3(1,0,0)): return V3(-1,0,0)
        elif shape in (NS, AN, AS):
            if self.world.is_conductor(pos + V3(0,0,-1)): return V3(0,0,1)
            if self.world.is_conductor(pos + V3(0,0,1)): return V3(0,0,-1)
        return ZERO

    def calculate_boost(self, delta, pos, state_pos):
        b = self.world.state(state_pos)
        if not (b and b[0] in (EW, NS, AE, AW, AN, AS) and b[1]): return delta
        if delta.length() > 0.01: return delta.normalize() * (delta.length() + 0.06)
        power = self.get_redstone_direction(pos)
        if power.length_sq() <= 0: return delta
        return power * (delta.length() + 0.2)

    def apply_natural_slowdown(self, m): return m * V3(self.slowdown, 0.0, self.slowdown)

    def calculate_track_speed(self, delta, ti, pos, shape):
        new_delta = delta
        if not ti["slope"]:
            sloped = self.calculate_slope_speed(new_delta, shape)
            if sloped.horizontal().length_sq() != new_delta.horizontal().length_sq():
                ti["slope"] = True; new_delta = sloped
        if not ti["halt"]:
            halted = self.calculate_halt(new_delta, pos)
            if halted.horizontal().length_sq() != new_delta.horizontal().length_sq():
                ti["halt"] = True; new_delta = halted
        if ti["first"]:
            nd = self.apply_natural_slowdown(new_delta)
            if nd.length_sq() > 0.0:
                speed = min(nd.length(), self.getMaxSpeed())
                nd = nd.normalize() * speed
            new_delta = nd
        if not ti["boost"]:
            boosted = self.calculate_boost(new_delta, pos, pos)
            if boosted.horizontal().length_sq() != new_delta.horizontal().length_sq():
                ti["boost"] = True; new_delta = boosted
        return new_delta

    def rest_at_v_shape(self, cur, new):
        if self.vel.length_sq() < 0.005 and new in SLOPES and is_decending(self.vel, cur) and not is_decending(self.vel, new):
            self.vel = ZERO; return True
        return False

    def step_along_track(self, pos, shape, movement_left):
        if movement_left < 1e-5: return 0.0
        old_position = self.pos
        exit0, exit1 = exits(shape)
        movement = V3(self.vel.x, 0, self.vel.z)
        if movement.horizontal_length() < 1e-5:
            self.vel = ZERO; return 0.0
        in_hill = exit0.y != exit1.y
        h_in = V3(exit1.x*0.5, 0, exit1.z*0.5); h_out = V3(exit0.x*0.5, 0, exit0.z*0.5)
        if movement.dot(h_out) < movement.dot(h_in): h_out = h_in
        out_pos = V3(pos.x+0.5, pos.y, pos.z+0.5) + V3(h_out.x, 0.1, h_out.z) + h_out.normalize().scale(1e-5)
        if in_hill and not is_decending(movement, shape): out_pos = out_pos + V3(0, 1.0, 0)
        towards_out = (out_pos - old_position).normalize()
        if towards_out.horizontal_length() == 0.0: return movement_left
        movement = towards_out * (movement.horizontal_length() / towards_out.horizontal_length())
        new_position = old_position + movement.normalize() * (movement_left * (SQRT2 if in_hill else 1.0))
        if old_position.distance_to_sq(out_pos) <= old_position.distance_to_sq(new_position):
            movement_left = (out_pos - new_position).horizontal_length(); new_position = out_pos
        else:
            movement_left = 0.0
        self.move(new_position - old_position)
        new_block = V3(int(math.floor(self.pos.x)), int(math.floor(self.pos.y)), int(math.floor(self.pos.z)))
        if in_hill:
            if self.world.is_rail(new_block):
                if self.rest_at_v_shape(shape, self.world.shape(new_block)): return 0.0
            hdist = (out_pos.horizontal() - self.pos.horizontal()).length()
            project_y = out_pos.y + (hdist if is_decending(movement, shape) else -hdist)
            if self.pos.y < project_y: self.pos = V3(self.pos.x, project_y, self.pos.z)
        if self.pos.distance_to(old_position) < 1e-5 and new_position.distance_to(old_position) > 1e-5:
            self.vel = ZERO; return 0.0
        self.vel = movement
        return movement_left

    def come_off_track(self):
        max_speed = self.getMaxSpeed()
        m = self.vel
        self.vel = V3(max(-max_speed, min(max_speed, m.x)), m.y, max(-max_speed, min(max_speed, m.z)))
        self.move(self.vel)
        self.vel = self.vel * 0.95

    def tick(self, trace=False):
        pos = self.get_current_block_pos_or_rail_below()
        state = self.world.state(pos)
        on_rails = state is not None and state[0] is not None
        if self.first_tick:
            self.on_rails = on_rails
            if on_rails: self.adjust_to_rails(pos, True)
        self.apply_gravity()
        if self.on_rails != on_rails:
            self.on_rails = on_rails
            if on_rails: self.adjust_to_rails(pos, False)
        if on_rails:
            ti = {"first": True, "slope": False, "halt": False, "boost": False, "movement_left": 0.0}
            guard = 0
            while (ti["first"] or ti["movement_left"] > 1e-5) and self.alive and guard < 10:
                guard += 1
                initial = self.vel
                pos = self.get_current_block_pos_or_rail_below()
                state = self.world.state(pos)
                on = state is not None and state[0] is not None
                if self.on_rails != on:
                    self.on_rails = on
                    if on: self.adjust_to_rails(pos, False)
                if on:
                    shape = state[0]
                    new_delta = self.calculate_track_speed(initial.horizontal(), ti, pos, shape)
                    if ti["first"]: ti["movement_left"] = new_delta.horizontal_length()
                    else: ti["movement_left"] += new_delta.horizontal_length() - initial.horizontal_length()
                    self.vel = new_delta
                    before = self.pos
                    ti["movement_left"] = self.step_along_track(pos, shape, ti["movement_left"])
                    if trace: print(f"    iter block=({pos.x:.0f},{pos.y:.0f},{pos.z:.0f}) {shape} vel={new_delta} pos {before} -> {self.pos}")
                else:
                    self.come_off_track(); ti["movement_left"] = 0.0
                ti["first"] = False
        else:
            self.come_off_track()
        self.first_tick = False
        return "NaN" if self.pos.x != self.pos.x else None


def build_track():
    w = World()
    for x in range(0, 5): w.set_rail(x, 70, 0, EW, powered=True)
    w.set_rail(5, 70, 0, AE, powered=True)
    for x in range(6, 16): w.set_rail(x, 71, 0, EW, powered=True)
    w.set_conductor(-1, 70, 0)
    return w

if __name__ == "__main__":
    for name, speed, rider in [("vanilla 0.4", 0.4, False), ("golden 2.0", 2.0, False), ("golden 8.0 (20x on HSR)", 8.0, False)]:
        w = build_track()
        c = Minecart(w, speed, V3(0.5, 70.5, 0), V3(speed, 0, 0), rider=rider)
        print(f"--- {name} ---")
        bad = None
        for t in range(20):
            r = c.tick()
            if t < 4 or r:
                print(f"t={t+1:2d} pos=({c.pos.x:.2f},{c.pos.y:.2f}) v=({c.vel.x:.2f},{c.vel.y:.2f}) on={c.on_rails}{'  <-- ' + r if r else ''}")
            if r: bad = r; break
            if c.pos.x > 14: print("... continued past the slope top"); break
        print()
