#!/usr/bin/env bash
# Rebuild every asset from source.  Requires: pip install bpy==4.2.0 ; npm install
cd "$(dirname "$0")/../.." || exit 1
node models/scripts/dump_enemies.mjs
(cd models/scripts && python3 -c "import common; common.reset(); common.build_textures()")
# (bpy may segfault while the interpreter exits; files are already written by then)
(cd models/scripts && python3 creatures.py; python3 weapons.py; python3 props.py)
node models/scripts/optimize.mjs
