#!/bin/sh
# Snapshot the working tree (git metadata lives outside the Windows mount).
GD="$HOME/mcmod.git"
cd /mnt/d/Projects/MinecraftMod || exit 1
git --git-dir="$GD" --work-tree=. add -A
git --git-dir="$GD" --work-tree=. commit -q -m "${1:-snapshot}" && echo "committed: ${1:-snapshot}"
git --git-dir="$GD" --work-tree=. log --oneline | head -5
