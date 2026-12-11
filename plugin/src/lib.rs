//! For Scale: puts a familiar object, at its real size, next to the part in the open design.
//!
//! Coins are built as exact cylinders. Everything else is a low-poly mesh baked by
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
    /// Its colour, `#rrggbb`, or `None` to keep the default look.
    color: Option<&'static str>,
}

const MESHES: &[MeshObject] = &[
    MeshObject { key: "banana", name: "Banana for scale", bytes: include_bytes!("../../models/banana.bin"), color: Some("#F2D13A") },
    MeshObject { key: "cat", name: "Cat for scale", bytes: include_bytes!("../../models/cat.bin"), color: None },
    MeshObject { key: "dog", name: "Dog for scale", bytes: include_bytes!("../../models/dog.bin"), color: None },
    MeshObject { key: "human", name: "Person for scale", bytes: include_bytes!("../../models/human.bin"), color: None },
    MeshObject { key: "elephant", name: "Elephant for scale", bytes: include_bytes!("../../models/elephant.bin"), color: None },
    MeshObject { key: "empire_state", name: "Empire State Building for scale", bytes: include_bytes!("../../models/empire-state.bin"), color: None },
];

/// A coin: key, name, diameter and thickness in mm, and colour.
const COINS: &[(&str, &str, f64, f64, &str)] =
    &[("penny", "US penny for scale", 19.05, 1.52, "#B4683C"), ("euro", "1 euro coin for scale", 23.25, 2.33, "#C8A94E")];

impl Guest for Plugin {
    fn execute(entry: String, params: String) -> Result<String, PluginError> {
        if entry != "add" {
            return Err(invalid("entry", format!("no entry `{entry}`")));
        }
        let params: Value = serde_json::from_str(&params).map_err(|e| invalid("params", e))?;
        let key = params.get("object").and_then(Value::as_str).unwrap_or("banana");
        let design = design_box()?;

        if let Some(&(_, name, diameter, thickness, color)) = COINS.iter().find(|c| c.0 == key) {
            let [x, y, z] = place(design, diameter, diameter);
            let args = json!({
                "diameter": diameter, "height": thickness, "base": [x, y, z],
                "operation": "new_body", "name": name, "body_name": name
            });
            commands::run("solid.cylinder", &args.to_string())?;
            commands::run("appearance.assign", &json!({"bodies": [name], "color": color}).to_string())?;
            return Ok(json!({"object": key, "size_mm": [diameter, diameter, thickness]}).to_string());
        }

        let object = MESHES.iter().find(|m| m.key == key).ok_or_else(|| invalid("object", format!("unknown object `{key}`")))?;
        let mesh = Mesh::read(object.bytes).ok_or_else(|| invalid("object", format!("the {key} model is damaged")))?;
        let size = mesh.size();
        let at = place(design, size[0], size[1]);
        let positions: Vec<f64> = mesh
            .positions
            .chunks_exact(3)
            .flat_map(|p| [round(p[0] + at[0]), round(p[1] + at[1]), round(p[2] + at[2])])
            .collect();
        let feature = json!({
            "type": "mesh_import", "name": object.name, "file": format!("{key}.glb"),
            "meshes": [{"name": object.name, "positions": positions, "triangles": mesh.triangles}]
        });
        commands::run("timeline.add", &json!({"feature": feature}).to_string())?;
        if let Some(color) = object.color {
            commands::run("appearance.assign", &json!({"bodies": [object.name], "color": color}).to_string())?;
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

/// The baked format: u32 vertex count, u32 triangle count, f32 xyz each, u32 abc each.
struct Mesh {
    positions: Vec<f64>,
    triangles: Vec<u32>,
}

impl Mesh {
    fn read(bytes: &[u8]) -> Option<Mesh> {
        let word = |i: usize| -> Option<[u8; 4]> { bytes.get(i..i + 4)?.try_into().ok() };
        let vertices = u32::from_le_bytes(word(0)?) as usize;
        let triangles = u32::from_le_bytes(word(4)?) as usize;
        let tri_start = 8 + vertices.checked_mul(12)?;
        if bytes.len() != tri_start.checked_add(triangles.checked_mul(12)?)? {
            return None;
        }
        let positions = (0..vertices * 3).map(|i| word(8 + i * 4).map(|w| f64::from(f32::from_le_bytes(w)))).collect::<Option<Vec<_>>>()?;
        let triangles = (0..triangles * 3).map(|i| word(tri_start + i * 4).map(u32::from_le_bytes)).collect::<Option<Vec<_>>>()?;
        triangles.iter().all(|&t| (t as usize) < vertices).then_some(Mesh { positions, triangles })
    }

    /// Width, depth and height in mm.
    fn size(&self) -> [f64; 3] {
        let mut lo = [f64::INFINITY; 3];
        let mut hi = [f64::NEG_INFINITY; 3];
        for p in self.positions.chunks_exact(3) {
            for k in 0..3 {
                lo[k] = lo[k].min(p[k]);
                hi[k] = hi[k].max(p[k]);
            }
        }
        [round(hi[0] - lo[0]), round(hi[1] - lo[1]), round(hi[2] - lo[2])]
    }
}

fn invalid(field: &str, reason: impl ToString) -> PluginError {
    PluginError::InvalidInput(FieldFailure { field: field.into(), reason: reason.to_string() })
}

export!(Plugin);
