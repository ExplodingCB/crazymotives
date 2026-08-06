#!/bin/sh
# Pre-ship checks. Run before copying a jar to dist/.
cd /mnt/d/Projects/MinecraftMod || exit 1
python3 - <<'PY'
import json, os, zipfile, sys
fail = []
REQUIRED = {"AbstractMinecartMixin","AbstractMinecartSpeedMixin","MinecartBehaviorAccessor",
            "NewMinecartBehaviorMixin","OldMinecartBehaviorMixin"}
got = set(json.load(open("src/main/resources/crazymotives.mixins.json"))["mixins"])
if got != REQUIRED:
    fail.append(f"mixins.json mismatch: missing {sorted(REQUIRED-got)} unexpected {sorted(got-REQUIRED)}")
srcs = {os.path.join(r,f).split('/java/')[-1][:-5]
        for r,_,fs in os.walk("src") for f in fs if f.endswith(".java")}
jar = "build/libs/crazymotives-1.0.0.jar"
if os.path.exists(jar):
    cls = {n[:-6] for n in zipfile.ZipFile(jar).namelist() if n.endswith(".class") and "$" not in n}
    if srcs - cls: fail.append(f"jar missing classes: {sorted(srcs-cls)}")
else:
    fail.append("jar not built")
print("\n".join("FAIL: "+f for f in fail) if fail else "preflight OK: mixins intact, jar class-parity clean")
sys.exit(1 if fail else 0)
PY
