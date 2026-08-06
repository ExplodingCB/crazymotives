#!/usr/bin/env python3
"""Apply the staged ballast-ceiling fix (tools/pending_ballast_ceiling.json).
Run when src/ is free:  python3 tools/apply_pending.py
"""
import json, sys
S = "/mnt/d/Projects/MinecraftMod/src/main/java/com/crazymotives/"
edits = json.load(open("/mnt/d/Projects/MinecraftMod/tools/pending_ballast_ceiling.json"))
for rel, pairs in edits.items():
    p = S + rel
    s = open(p).read()
    for old, new in pairs:
        if new.strip() in s:
            print('already applied:', rel); continue
        if old not in s:
            print('ANCHOR MISSING in', rel); sys.exit(1)
        s = s.replace(old, new, 1)
    open(p, 'w').write(s)
    print('patched', rel)
