#!/bin/sh
# Bakes every model in models-src/ into models/ at its real size, one part per colour.
# Animated models are baked in their Idle pose, not their rest pose (a T-pose for the person).
# Animals are turned side-on (--yaw -90), facing -X, towards the part they stand beside, so a
# front view shows them in profile; the person keeps facing the front.
set -e
cd "$(dirname "$0")/.."
B="python -I tools/bake.py"
$B models-src/banana.glb models/banana.bin --yaw -90 --target-mm 180 --measure length \
  --part yellow=peel --part brownDark=tips --color peel=#F2D13A
$B models-src/cat.glb models/cat.bin --yaw 180 --target-mm 330 \
  --part body=fur --part ear=ears --part white="white fur" --part spot=spots
$B models-src/chicken.glb models/chicken.bin --yaw -90 --target-mm 360 \
  --part "#8d300f=feathers" --part "#e9393c=comb" --part "#de9755=beak and feet" --part "#370000=eyes"
$B models-src/dog.glb models/dog.bin --yaw -90 --target-mm 500 --pose Idle \
  --part Main=coat --part Main_Light="light coat" --part Black="nose and eyes" \
  --part Eyes_Pupil="nose and eyes" --part Eyes_Black="nose and eyes" --part Eyes_White="eye whites"
$B models-src/human.glb models/human.bin --target-mm 1750 --pose "HumanArmature|Man_Idle" \
  --part Shirt=shirt --part Skin=skin --part Pants="trousers and hair" --part Hair="trousers and hair" \
  --part Eyes="trousers and hair" --part Socks=shoes
# The horse holds its head low in its Idle pose: 2.1 m to the top puts its shoulder at 1.6 m.
$B models-src/horse.glb models/horse.bin --yaw -90 --target-mm 2100 --pose Idle \
  --part Main=coat --part Main_Dark="dark coat" --part Main_Light="light coat" --part Hair="mane and tail" \
  --part Muzzle=muzzle --part Hooves=hooves --part Eye_Black=eyes --part Eye_White=eyes
$B models-src/elephant.glb models/elephant.bin --yaw -90 --target-mm 3200 \
  --nearest "#4b4b49=skin" --nearest "#f4efec=tusks" --color skin=#8E8A84
# The T. rex model holds its big head high: scaled by height (4.5 m to the top of its head), in its
# rest pose, which keeps the tail level instead of raised.
$B models-src/trex.glb models/trex.bin --yaw -90 --target-mm 4500 \
  --part Green=skin --part LightGreen=stripes --part LightYellow=belly --part Red=mouth --part Black="eyes and claws"
$B models-src/whale.glb models/whale.bin --yaw -90 --target-mm 14000 --measure length --part Top=back --part Bottom=belly
# The Diplodocus model's tail is short for the animal: 22 m long puts its back at about 4.4 m, as
# the real animal's hips (it was 24 to 26 m long).
$B models-src/diplodocus.glb models/diplodocus.bin --yaw -90 --target-mm 22000 --measure length \
  --part "#656474=skin" --part "#ba9f98=belly" --part "#1b1612=eyes and claws"
$B models-src/empire-state.glb models/empire-state.bin --target-mm 443200 --part mat22=walls --part mat23=windows
