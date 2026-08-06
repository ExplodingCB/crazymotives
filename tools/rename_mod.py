#!/usr/bin/env python3
"""Mechanical rename: goldenminecart -> crazymotives.

Usage:
  python3 tools/rename_mod.py            # dry run (prints every change)
  python3 tools/rename_mod.py --apply    # do it

Renames: mod id / resource namespaces / package / gradle names / mixin config / entrypoint classes.
KEEPS: the golden minecart's own ids and display names (golden_minecart, "Golden Minecart",
GoldenMinecart* entity/item/renderer classes) - it is still one cart inside the Crazymotives mod.
"""
import os, sys, shutil

ROOT = "/mnt/d/Projects/MinecraftMod"
SKIP_DIRS = {".git", "build", "run", ".gradle", ".tools", "gradle"}
TEXT_EXT = {".java", ".json", ".gradle", ".properties", ".md", ".txt", ".mcmeta", ".py", ".sh"}

# order matters (longest / most specific first)
REPLACEMENTS = [
    ("GoldenMinecartModClient", "CrazymotivesModClient"),
    ("GoldenMinecartMod",       "CrazymotivesMod"),
    ("com.goldenminecart",      "com.crazymotives"),
    ("com/goldenminecart",      "com/crazymotives"),
    ("goldenminecart",          "crazymotives"),
    ("golden-minecart",         "crazymotives"),
]

# fabric.mod.json display strings handled separately
SPECIAL = [
    ('"name": "Golden Minecart"', '"name": "Crazymotives"'),
    ('rootProject.name = \'golden-minecart\'', "rootProject.name = 'crazymotives'"),
]

DIR_MOVES = [
    ("src/main/java/com/goldenminecart",        "src/main/java/com/crazymotives"),
    ("src/client/java/com/goldenminecart",      "src/client/java/com/crazymotives"),
    ("src/main/resources/assets/goldenminecart","src/main/resources/assets/crazymotives"),
    ("src/main/resources/data/goldenminecart",  "src/main/resources/data/crazymotives"),
    ("src/client/resources/assets/goldenminecart","src/client/resources/assets/crazymotives"),
]

FILE_MOVES = [
    ("GoldenMinecartMod.java",       "CrazymotivesMod.java"),
    ("GoldenMinecartModClient.java", "CrazymotivesModClient.java"),
    ("goldenminecart.mixins.json",   "crazymotives.mixins.json"),
    ("goldenminecart.client.mixins.json", "crazymotives.client.mixins.json"),
]

def walk_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            yield os.path.join(dirpath, f)

def main(apply):
    changed = []
    # 1. content
    for path in walk_files():
        if os.path.splitext(path)[1] not in TEXT_EXT:
            continue
        if os.path.basename(path) == "rename_mod.py":
            continue
        try:
            src = open(path, encoding="utf-8").read()
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        out = src
        for a, b in SPECIAL:
            out = out.replace(a, b)
        for a, b in REPLACEMENTS:
            out = out.replace(a, b)
        if out != src:
            n = sum(src.count(a) for a, _ in REPLACEMENTS)
            changed.append((os.path.relpath(path, ROOT), n))
            if apply:
                open(path, "w", encoding="utf-8").write(out)
    print(f"content: {len(changed)} files")
    for rel, n in sorted(changed):
        print(f"   {rel}  ({n} hits)")

    # 2. file renames (before dir moves)
    for old, new in FILE_MOVES:
        for path in list(walk_files()):
            if os.path.basename(path) == old:
                dst = os.path.join(os.path.dirname(path), new)
                print(f"file:  {os.path.relpath(path, ROOT)} -> {new}")
                if apply:
                    shutil.move(path, dst)

    # 3. directory moves
    for old, new in DIR_MOVES:
        o, n = os.path.join(ROOT, old), os.path.join(ROOT, new)
        if os.path.isdir(o):
            print(f"dir:   {old} -> {new}")
            if apply:
                os.makedirs(os.path.dirname(n), exist_ok=True)
                if os.path.isdir(n):
                    for item in os.listdir(o):
                        shutil.move(os.path.join(o, item), os.path.join(n, item))
                    os.rmdir(o)
                else:
                    shutil.move(o, n)

    print("\nDRY RUN — nothing written. Re-run with --apply" if not apply else "\nAPPLIED.")

if __name__ == "__main__":
    main("--apply" in sys.argv)
