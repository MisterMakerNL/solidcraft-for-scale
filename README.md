![Opensourcecad.nl For scale plugin: a banana, made for SolidCraft](docs/images/cover.png)
# Opensourcecad.nl For scale plugin

A [SolidCraft](https://github.com/tangency-labs/solidcraft) plugin that puts a familiar object at
its real size next to your part, so a picture shows how big it is.

![A part with a 1 euro coin, a US penny and a banana beside it](docs/images/desk.png)

**Model › For Scale** asks what you want beside your part, with a picture of each:

![The For Scale dialog: a search box, a large picture of the chosen object and a grid of the others](docs/images/dialog.png)


| Choice | Size |
|---|---|
| US penny | Ø 19.05 × 1.52 mm (an exact cylinder) |
| 1 euro coin | Ø 23.25 × 2.33 mm (an exact cylinder) |
| UK pound coin | 23.43 mm across, 2.8 mm thick (an exact 12-sided prism) |
| Banana | 180 mm long |
| Cat, sitting | 330 mm tall |
| Chicken | 360 mm tall |
| Dog (Shiba Inu) | 500 mm tall |
| Person | 1.75 m tall |
| Horse | 1.6 m at the shoulder |
| Elephant | 3.2 m tall |
| T. rex | 4.5 m tall (head held high) |
| Humpback whale | 14 m long |
| Diplodocus | 22 m long, back about 4.4 m high |
| Empire State Building | 443.2 m tall |

Each object comes in colour: one body per colour (for example "Dog for scale (coat)"), all in
one feature.

![From a coin to a Diplodocus: every object side by side at real size, seen from the front](docs/images/lineup.png)

![Close up: the part, the pound coin, the banana, the cat, the chicken, the dog, the person and the horse](docs/images/lineup-small.png)

The object stands on the lowest point of your design, just past it on +X and centred on it in Y
(at the origin in an empty design). Animals stand side-on, facing your part, so the Front view
shows them in profile. It is an ordinary feature: one undo step, and it stays in the
design without the plugin. Delete it when you are done.

## Install

In SolidCraft, **Preferences › Plugins › Install from URL…** and paste `MisterMakerNL/solidcraft-for-scale`,
or download `for-scale.zip` from the latest release and use **Install plugin…**. It asks for no
folders or other permissions.

## Build

Needs Rust with `wasm32-unknown-unknown`, `wasm-tools` and `solidcraft-cli`.

```sh
sh build.sh                                    # package/for-scale/for-scale.wasm and dist/for-scale.zip
solidcraft-cli plugin check package/for-scale
solidcraft-cli plugin test package/for-scale --require-cases
```

To change or add a model, bake a `.glb` with `python tools/bake.py in.glb models/name.bin --target-mm N`
(`--measure length` for the longest side instead of the height; `--part MATERIAL=LABEL` names or
merges colour parts, `--color LABEL=#rrggbb` overrides one). `tools/bake-all.sh` bakes the
current models. Add it to `MESHES` in
`plugin/src/lib.rs` and to the dropdown in `plugin.json`, and credit it in ATTRIBUTION.md. Its dropdown picture is a render of the plugin's own result:
`solidcraft-cli plugin test package/for-scale --out out`, then
`solidcraft-cli snapshot --in out/<name>.sc --out package/for-scale/pictures/<name>.png --width 512 --height 512 --view iso --no-grid --no-axes --transparent`.

## Credits

The models come from [Poly Pizza](https://poly.pizza): Kenney, Quaternius (CC0), elkiotbear,
Poly by Google and Courday Farnam (CC BY 3.0). Details in [ATTRIBUTION.md](ATTRIBUTION.md).
