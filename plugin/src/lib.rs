//! Opensourcecad.nl For scale plugin: puts a familiar object, at its real size, next to the part in the open design.
//!
//! Coins are built exactly: a cylinder, or a sketched polygon extruded for the 12-sided pound. Everything else is a low-poly mesh baked by
//! `tools/bake.py` (millimetres, Z up, centred on X/Y, standing on Z = 0) and added as an
//! ordinary mesh import feature through `timeline.add`, so it stays after the plugin is removed.

wit_bindgen::generate!({ path: "wit", world: "command-plugin" });

use craft::plugin::commands;
use craft::plugin::types::{FieldFailure, PluginError};
use exports::craft::plugin::entry::Guest;
use serde_json::{Value, json};

struct Plugin;

/// A baked mesh: what the dropdown names it, the name it gets in the design, and its bytes.
struct MeshObject {
    key: &'static str,
    name: &'static str,
    bytes: &'static [u8],
}

const MESHES: &[MeshObject] = &[
    MeshObject { key: "banana", name: "Banana for scale", bytes: include_bytes!("../../models/banana.bin") },
    MeshObject { key: "cat", name: "Cat for scale", bytes: include_bytes!("../../models/cat.bin") },
    MeshObject { key: "chicken", name: "Chicken for scale", bytes: include_bytes!("../../models/chicken.bin") },
    MeshObject { key: "dog", name: "Dog for scale", bytes: include_bytes!("../../models/dog.bin") },
    MeshObject { key: "human", name: "Person for scale", bytes: include_bytes!("../../models/human.bin") },
    MeshObject { key: "horse", name: "Horse for scale", bytes: include_bytes!("../../models/horse.bin") },
    MeshObject { key: "elephant", name: "Elephant for scale", bytes: include_bytes!("../../models/elephant.bin") },
    MeshObject { key: "trex", name: "T. rex for scale", bytes: include_bytes!("../../models/trex.bin") },
    MeshObject { key: "whale", name: "Humpback whale for scale", bytes: include_bytes!("../../models/whale.bin") },
    MeshObject { key: "diplodocus", name: "Diplodocus for scale", bytes: include_bytes!("../../models/diplodocus.bin") },
    MeshObject { key: "empire_state", name: "Empire State Building for scale", bytes: include_bytes!("../../models/empire-state.bin") },
];

/// A coin: its key and name, its size across (across the corners when it has sides) and
/// thickness in mm, its colour, and its number of sides: 0 for a round coin.
struct Coin {
    key: &'static str,
    name: &'static str,
    across: f64,
    thickness: f64,
    color: &'static str,
    sides: u32,
}

const COINS: &[Coin] = &[
    Coin { key: "penny", name: "US penny for scale", across: 19.05, thickness: 1.52, color: "#B4683C", sides: 0 },
    Coin { key: "euro", name: "1 euro coin for scale", across: 23.25, thickness: 2.33, color: "#C8A94E", sides: 0 },
    Coin { key: "pound", name: "UK pound coin for scale", across: 23.43, thickness: 2.8, color: "#D4B45A", sides: 12 },
];

impl Guest for Plugin {
    fn execute(entry: String, params: String) -> Result<String, PluginError> {
        if entry != "add" {
            return Err(invalid("entry", format!("no entry `{entry}`")));
        }
        let params: Value = serde_json::from_str(&params).map_err(|e| invalid("params", e))?;
        let key = params.get("object").and_then(Value::as_str).unwrap_or("banana");
        let design = design_box()?;

        if let Some(coin) = COINS.iter().find(|c| c.key == key) {
            let [x, y, z] = place(design, coin.across, coin.across);
            if coin.sides == 0 {
                let args = json!({
                    "diameter": coin.across, "height": coin.thickness, "base": [x, y, z],
                    "operation": "new_body", "name": coin.name, "body_name": coin.name
                });
                commands::run("solid.cylinder", &args.to_string())?;
            } else {
                // A regular polygon prism: sketched on the floor, corners on the coin's circle.
                commands::run("sketch.create", &json!({"plane": "XY", "offset": z}).to_string())?;
                let polygon = json!({"center": [x, y], "radius": coin.across / 2.0, "sides": coin.sides});
                commands::run("sketch.polygon.inscribed", &polygon.to_string())?;
                commands::run("sketch.finish", "{}")?;
                let extrude = json!({"distance": coin.thickness, "operation": "new", "name": coin.name, "body_name": coin.name});
                commands::run("solid.extrude", &extrude.to_string())?;
            }
            commands::run("appearance.assign", &json!({"bodies": [coin.name], "color": coin.color}).to_string())?;
            return Ok(json!({"object": key, "size_mm": [coin.across, coin.across, coin.thickness]}).to_string());
        }

        let object = MESHES.iter().find(|m| m.key == key).ok_or_else(|| invalid("object", format!("unknown object `{key}`")))?;
        let parts = Part::read_all(object.bytes).ok_or_else(|| invalid("object", format!("the {key} model is damaged")))?;
        let size = size_of(&parts);
        let at = place(design, size[0], size[1]);
        let meshes: Vec<Value> = parts
            .iter()
            .map(|part| {
                let positions: Vec<f64> =
                    part.positions.chunks_exact(3).flat_map(|p| [round(p[0] + at[0]), round(p[1] + at[1]), round(p[2] + at[2])]).collect();
                json!({"name": part_name(object.name, &part.label, parts.len()), "positions": positions, "triangles": part.triangles})
            })
            .collect();
        let feature = json!({"type": "mesh_import", "name": object.name, "file": format!("{key}.glb"), "meshes": meshes});
        commands::run("timeline.add", &json!({"feature": feature}).to_string())?;
        for part in &parts {
            let body = part_name(object.name, &part.label, parts.len());
            commands::run("appearance.assign", &json!({"bodies": [body], "color": part.color}).to_string())?;
        }
        Ok(json!({"object": key, "size_mm": size}).to_string())
    }
}

/// The box around every body in the design, or `None` for an empty design.
fn design_box() -> Result<Option<([f64; 3], [f64; 3])>, PluginError> {
    let reply = commands::run("inspect.measure", "{}")?;
    let reply: Value = serde_json::from_str(&reply).map_err(|e| invalid("inspect.measure", e))?;
    let mut lo = [f64::INFINITY; 3];
    let mut hi = [f64::NEG_INFINITY; 3];
    for body in reply.get("bodies").and_then(Value::as_array).into_iter().flatten() {
        let corner = |k: &str| -> Option<[f64; 3]> {
            let a = body.get("bbox")?.get(k)?.as_array()?;
            Some([a.first()?.as_f64()?, a.get(1)?.as_f64()?, a.get(2)?.as_f64()?])
        };
        if let (Some(min), Some(max)) = (corner("min"), corner("max")) {
            for k in 0..3 {
                lo[k] = lo[k].min(min[k]);
                hi[k] = hi[k].max(max[k]);
            }
        }
    }
    Ok(lo[0].is_finite().then_some((lo, hi)))
}

/// Where an object `width` (X) by `depth` (Y) goes: its centre, beside the design on +X with a
/// gap, centred on the design's Y and standing on its lowest point. An empty design: the origin.
fn place(design: Option<([f64; 3], [f64; 3])>, width: f64, _depth: f64) -> [f64; 3] {
    match design {
        None => [0.0, 0.0, 0.0],
        Some((lo, hi)) => {
            let gap = (0.1 * width.max(hi[0] - lo[0])).max(5.0);
            [hi[0] + gap + width / 2.0, (lo[1] + hi[1]) / 2.0, lo[2]]
        }
    }
}

fn round(v: f64) -> f64 {
    (v * 100.0).round() / 100.0
}

/// A body's name: the object's, and the part's in brackets when there are several.
fn part_name(object: &str, part: &str, parts: usize) -> String {
    if parts > 1 { format!("{object} ({part})") } else { object.to_string() }
}

/// Width, depth and height in mm of all the parts together.
fn size_of(parts: &[Part]) -> [f64; 3] {
    let mut lo = [f64::INFINITY; 3];
    let mut hi = [f64::NEG_INFINITY; 3];
    for p in parts.iter().flat_map(|part| part.positions.chunks_exact(3)) {
        for k in 0..3 {
            lo[k] = lo[k].min(p[k]);
            hi[k] = hi[k].max(p[k]);
        }
    }
    [round(hi[0] - lo[0]), round(hi[1] - lo[1]), round(hi[2] - lo[2])]
}

/// One colour of a baked model (see `tools/bake.py` for the format).
struct Part {
    label: String,
    color: String,
    positions: Vec<f64>,
    triangles: Vec<u32>,
}

impl Part {
    fn read_all(bytes: &[u8]) -> Option<Vec<Part>> {
        let mut at = 0usize;
        let mut take = |n: usize| -> Option<&[u8]> {
            let slice = bytes.get(at..at.checked_add(n)?)?;
            at += n;
            Some(slice)
        };
        if take(4)? != b"FS2\0" {
            return None;
        }
        let word = |b: &[u8]| -> Option<u32> { Some(u32::from_le_bytes(b.try_into().ok()?)) };
        let count = word(take(4)?)?;
        let mut parts = Vec::new();
        for _ in 0..count {
            let rgb = take(4)?;
            let color = format!("#{:02X}{:02X}{:02X}", rgb[0], rgb[1], rgb[2]);
            let len = word(take(4)?)? as usize;
            let label = String::from_utf8(take(len)?.to_vec()).ok()?;
            let vertices = word(take(4)?)? as usize;
            let triangles = word(take(4)?)? as usize;
            let positions = take(vertices.checked_mul(12)?)?.chunks_exact(4).map(|w| word(w).map(|u| f64::from(f32::from_bits(u)))).collect::<Option<Vec<_>>>()?;
            let triangles = take(triangles.checked_mul(12)?)?.chunks_exact(4).map(word).collect::<Option<Vec<_>>>()?;
            if triangles.iter().any(|&t| t as usize >= vertices) {
                return None;
            }
            parts.push(Part { label, color, positions, triangles });
        }
        (at == bytes.len() && !parts.is_empty()).then_some(parts)
    }
}

fn invalid(field: &str, reason: impl ToString) -> PluginError {
    PluginError::InvalidInput(FieldFailure { field: field.into(), reason: reason.to_string() })
}

export!(Plugin);
