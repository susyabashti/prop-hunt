# Content pipeline

How a design in [`art/`](../../art/) becomes something the game loads from
[`content/`](../../content/). Following these rules means a look approved in the design system
carries into the game without being remade.

## Models

- **Format:** glTF 2.0 binary (`.glb`), one object per file.
- **Units and axes:** metres, +Y up, facing +Z. The origin sits at the centre of the base, so an
  object placed on the floor touches it.
- **Bevels are real geometry** on edges that form the silhouette. Smaller edges use the normal map.
- **Collision** is a second mesh in the same file named `collision`: one box, capsule or simple
  convex shape that matches the visible size. The spec requires hitboxes to match what players see.

| Object | Triangles, close up | Texture size |
| :--- | ---: | ---: |
| Hunter | 40,000 | 2048 |
| First-person weapon and gloves | 60,000 | 4096 |
| Tier 1 prop (large) | 12,000 | 2048 |
| Tier 2 prop (medium) | 8,000 | 1024 |
| Tier 3 prop (tiny) | 5,000 | 1024 |

These are ceilings, not goals. Tiny props get plenty because Hunters inspect them from very close.

### Characters

The model loader is not written yet. These are the limits it will be built to.

| | Limit |
| :--- | ---: |
| Bones in one skeleton | 128 |
| Bones pulling on one vertex | 4 |
| Expressions (morph targets) stored | 64 |
| Expressions blended at once | 8 |

- Keep the head as its own mesh part. Expressions then store only the head's vertices, which keeps
  memory small.
- Expressions store position and normal changes. Name each one, such as `smile` or `blink-left`.
- Animations are named too, and run at 30 keys per second. The game blends between them.

### Nothing may give a living Prop away

A living Prop, a decoy and a loose object of the same kind must look identical. Any effect meant to
make Props stand out applies to all three or to none. The rim light is for Hunters only: no Prop,
decoy or loose object ever gets one.

## Textures

| Map | Channels | Colour space |
| :--- | :--- | :--- |
| Base colour | RGB, plus alpha if needed | sRGB |
| Surface | R occlusion, G roughness, B metalness (the glTF layout) | Linear |
| Normal | OpenGL direction (+Y up), as glTF requires | Linear |
| Wear mask | R edge wear, G crevice dirt, B paint coverage, A pattern | Linear |

The wear mask is our own addition. It lets one weapon or prop show every condition from Factory
New to Battle-Scarred without a new set of textures.

Paint no lighting into base colour. Keep it between about 0.04 and 0.85 so bounced light behaves.

## Materials

Materials use glTF's standard surface plus its official extensions, so they preview correctly in
browser viewers as well as in the game.

| Look in the spec | How it is stored |
| :--- | :--- |
| Wood, stone, plaster, painted surfaces | Standard metallic-roughness |
| Brushed brass, iron, steel | Metalness 1 plus `KHR_materials_anisotropy` |
| Glazed ceramic, glossy paint, candy coat | `KHR_materials_clearcoat` |
| Pearlescent finishes | `KHR_materials_iridescence` |
| Velvet, burlap, felt | `KHR_materials_sheen` |
| Glass and liquids | `KHR_materials_transmission`, `_ior`, `_volume` |
| Lamps, forge, glowing liquid | `emissive` plus `KHR_materials_emissive_strength` |
| Skin | Extra field `subsurface`: RGB colour and a radius in millimetres |
| Wet stone | Extra field `wetness`: 0 to 1, darkens and smooths the surface |

## Lighting to preview under

The art book was approved on 24 December 2026, and its stage light is the reference. The game's copy of
those numbers is in `game/render/look.cpp`, one set for each phase of a match: Hiding, Active Hunt and
Final Frenzy. The `mac_light` test draws the same plain shapes in the game and fails if a colour lit by
the sun or sky drifts from the art book.

The sky a player sees has its own colours, separate from the light the sky casts. Haze at the horizon matches
the art book's backdrop. The stage has
no visible sky, so the blues above it come from the spec.
