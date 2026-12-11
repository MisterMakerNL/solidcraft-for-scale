#!/bin/sh
# Builds package/for-scale/for-scale.wasm and dist/for-scale.zip.
set -e
cd "$(dirname "$0")/plugin"
cargo build --release --target wasm32-unknown-unknown --target-dir target
wasm-tools component new target/wasm32-unknown-unknown/release/for_scale.wasm -o ../package/for-scale/for-scale.wasm
cp ../ATTRIBUTION.md ../LICENSE ../package/for-scale/
cd ../package/for-scale
mkdir -p ../../dist
rm -f ../../dist/for-scale.zip
if command -v zip >/dev/null 2>&1; then zip -q ../../dist/for-scale.zip plugin.json for-scale.wasm ATTRIBUTION.md LICENSE icons/*.svg pictures/*.png
else python -c "import zipfile; z=zipfile.ZipFile('../../dist/for-scale.zip','w',zipfile.ZIP_DEFLATED); import glob; [z.write(f) for f in ['plugin.json','for-scale.wasm','ATTRIBUTION.md','LICENSE']+sorted(glob.glob('icons/*.svg'))+sorted(glob.glob('pictures/*.png'))]"; fi
echo built dist/for-scale.zip
