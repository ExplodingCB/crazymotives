#!/usr/bin/env python3
"""Detect crafting-recipe collisions between Crazymotives and vanilla (and among our own).

A shaped recipe collides when the same grid arrangement can satisfy both recipes - e.g. the
wooden minecart was 5 planks in "P P"/"PPP", which is EXACTLY the boat recipe, so one of the
two silently became uncraftable. Tags are expanded, so "#minecraft:planks" vs "oak_planks"
is caught.

Usage: python3 tools/recipe_conflicts.py     (exit 1 if any conflict)
"""
import zipfile, json, os, glob, sys

JAR = "/tmp/mc-26.2-client.jar"
OURS = "/mnt/d/Projects/MinecraftMod/src/main/resources/data/crazymotives/recipe/*.json"

if not os.path.exists(JAR):
    print("SKIP: client jar not present at " + JAR); sys.exit(0)
z = zipfile.ZipFile(JAR)
_tags = {}

def resolve(ing):
    out = set()
    for it in (ing if isinstance(ing, list) else [ing]):
        if isinstance(it, dict): it = it.get("item") or it.get("tag") or ""
        if not isinstance(it, str): continue
        if it.startswith("#"):
            tag = it[1:]
            if tag not in _tags:
                ns, path = tag.split(":")
                p = "data/%s/tags/item/%s.json" % (ns, path)
                vals = []
                if p in z.namelist():
                    for v in json.loads(z.read(p))["values"]:
                        vals.append(v["id"] if isinstance(v, dict) else v)
                _tags[tag] = vals
            for v in _tags[tag]: out |= resolve(v)
        else:
            out.add(it)
    return out

def norm(r):
    if r.get("type") != "minecraft:crafting_shaped": return None
    pat = list(r["pattern"])
    while pat and not pat[0].strip(): pat.pop(0)
    while pat and not pat[-1].strip(): pat.pop()
    if not pat: return None
    lead = min((len(x) - len(x.lstrip())) for x in pat if x.strip())
    trail = min((len(x) - len(x.rstrip())) for x in pat if x.strip())
    pat = [x[lead:len(x)-trail if trail else len(x)] for x in pat]
    return pat, {k: resolve(v) for k, v in r.get("key", {}).items()}

def collide(a, b):
    pa, ka = a; pb, kb = b
    if len(pa) != len(pb) or any(len(x) != len(y) for x, y in zip(pa, pb)): return False
    for ra, rb in zip(pa, pb):
        for ca, cb in zip(ra, rb):
            if (ca == " ") != (cb == " "): return False
            if ca == " ": continue
            if not (ka.get(ca, set()) & kb.get(cb, set())): return False
    return True

vanilla = {}
for n in z.namelist():
    if n.startswith("data/minecraft/recipe/") and n.endswith(".json"):
        try:
            v = norm(json.loads(z.read(n)))
            if v: vanilla[n.split("/")[-1][:-5]] = v
        except Exception: pass

ours, bad = {}, []
for f in sorted(glob.glob(OURS)):
    v = norm(json.load(open(f)))
    if v: ours[os.path.basename(f)[:-5]] = v
for name, r in ours.items():
    for vn, vr in vanilla.items():
        if collide(r, vr): bad.append("%s collides with vanilla %s" % (name, vn))
ks = sorted(ours)
for i, a in enumerate(ks):
    for b in ks[i+1:]:
        if collide(ours[a], ours[b]): bad.append("%s collides with our own %s" % (a, b))

print("\n".join("RECIPE CONFLICT: " + b for b in bad) if bad
      else "recipe conflicts: none (%d ours vs %d vanilla shaped)" % (len(ours), len(vanilla)))
sys.exit(1 if bad else 0)
