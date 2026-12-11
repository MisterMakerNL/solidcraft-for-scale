#!/bin/sh
# Bakes every model in models-src/ into models/ at its real size, one part per colour.
set -e
cd "$(dirname "$0")/.."
B="python -I tools/bake.py"
$B models-src/banana.glb models/banana.bin --target-mm 180 --measure length \
  --part yellow=peel --part brownDark=tips --color peel=#F2D13A
$B models-src/cat.glb models/cat.bin --target-mm 300 \
  --part body=fur --part ear=ears --part white="white fur" --part spot=spots
$B models-src/dog.glb models/dog.bin --target-mm 500 \
  --part Main=coat --part Main_Light="light coat" --part Black="nose and eyes" \
  --part Eyes_Pupil="nose and eyes" --part Eyes_Black="nose and eyes" --part Eyes_White="eye whites"
$B models-src/human.glb models/human.bin --target-mm 1750 \
  --part Shirt=shirt --part Skin=skin --part Pants="trousers and hair" --part Hair="trousers and hair" \
  --part Eyes="trousers and hair" --part Socks=shoes
$B models-src/elephant.glb models/elephant.bin --target-mm 3200 --part Elephant_Mat=skin --color skin=#8E8A84
$B models-src/empire-state.glb models/empire-state.bin --target-mm 443200 --part mat22=walls --part mat23=windows
