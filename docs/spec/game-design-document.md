# Game Design Document (GDD): A Fistful of Props

**Genre:** Asymmetric Multiplayer Party Shooter / Prop Hunt (`4v4` to `6v6` standard lobbies)  
**Visual Pillar:** Stylized PBR ("Supercell Realism" — chunky, beveled silhouettes with physically accurate lighting, skin subsurface scattering, and reflective materials)  
**Gameplay Pillar:** Classic *Call of Duty* Prop Hunt cadence fused with *Counter-Strike 2*–grade weapon craft, finish systems, and tactile gunplay feel.

---

## 1. Core Concept & Match Ruleset (CoD-Style Prop Hunt)

### Match Format
* **Structure:** Best-of-N rounds (default: First to 4 round wins), swapping **Hunter** and **Prop** teams after every round.
* **Core Fantasy:** Hunters stalk handcrafted, sunlit miniature dioramas equipped with crisp, beautifully painted firearms; Props hide in plain sight as living objects ranging from giant wine barrels to tiny brass bells, baiting misses and pulling off last-second escapes.

### Match Phases & Timing
1. **Pre-Round / Hiding Phase (~30s):** Hunters spawn in a blind/locked staging state (frosted camera vignette, muted ambient audio, playful staging animations). Props scatter across the map to select their starting form and lock down hiding spots.
2. **Active Hunt (~3:00 – 3:30):** Hunters are released with infinite reserve ammo (magazine-based with crisp tactical reloads) and zero friendly-fire penalties. Props survive by blending in, baiting reloads, or breaking line-of-sight (LoS).
3. **Forced Whistle Cadence (every ~20s–25s):** Synchronized with a radial HUD countdown for Props, **all surviving Props emit a mandatory, diegetic spatialized whistle** to prevent infinite stalemates and drive dramatic micro-rotations.
4. **Final Frenzy (last ~30s):** Ambient lighting warms toward golden-hour peak, adaptive percussion ramps up, and Hunters gain a slight movement-speed and reload-speed boost.

### Core Prop Mechanics
* **Lock / Freeze & Free-Look Camera:** Props can toggle **Position Lock** (`RMB` / `L2`), snapping flush to the floor or wall, aligning to terrain slope normals, and disabling idle sway while retaining a **detached 360° orbit camera** to monitor approaching Hunters.
* **Limited Form Changes (`2–3 Charges` per round):** Props can swap into a random map-appropriate prop—or clone a targeted world prop—up to their charge limit.
* **Decoy Spawning (`3 Charges` per round):** Drops a stationary physical decoy matching the player's current mesh and angle to clutter sightlines and bait Hunter magazines.
* **Flashbang / Concussion Escape (`1 Charge` per round):** Triggers a localized AoE flash/smoke burst that briefly blinds and slows nearby Hunters, creating a tight window to sprint around cover and re-morph.
* **Silhouette & HP Scaling:**
  * **Tier 1 (Large):** `~150–200 HP` — high visibility, durable during chases.
  * **Tier 2 (Medium):** `~100–125 HP` — balanced camouflage and survivability.
  * **Tier 3 (Tiny / Quirky):** `~50–75 HP` — brittle (often 1–2 shot kills), paired with faster base sprint speed and tighter cornering.

---

## 2. Art Direction & Visual Bible: Stylized PBR ("Supercell Realism")

The target aesthetic lives on the razor edge between **chunky animated vinyl/toy exaggeration** and **physically accurate lighting and material response**.

### A. Geometry, Topology & Silhouettes
* **Beveled Chunkiness:** Avoid razor-sharp 90° edges. Every architectural corner, plank, stone, and prop uses generous **chamfered/beveled edges** so specular highlights cleanly trace silhouettes from any camera angle.
* **Iconic Proportions:** Exaggerated heroic shapes for Hunters (chunky boots, broad shoulders, expressive thick brows, oversized gloves) and slightly plump, handcrafted proportions for props.
* **Visual Hierarchy & Readability:**
  * **Environment Backdrop:** Slightly desaturated value range with soft atmospheric perspective.
  * **Characters & Interactive Props:** Higher chroma, crisper **rim lighting**, and stronger value separation so moving silhouettes remain immediately readable.

### B. PBR Materiality & Shader Fidelity
* **Character Skin (Subsurface Scattering):** Warm **SSS** on ears, noses, eyelids, and knuckles so directional sunlight softly bleeds through thin flesh, paired with a **dual-lobe specular** response (broad matte base plus subtle micro-sheen on cheekbones, brow ridges, and nose tips).
* **Wood & Painted Timber:** Deep sculpted wood-grain **normal maps** paired with **cavity/edge-wear masks** revealing raw lighter wood along high-friction corners. Roughness values (`~0.45–0.75`) distinguish sun-bleached matte planks from oiled satin crates.
* **Metals (Brass, Iron, Gold, Copper):** High-metalness (`~0.9–1.0`) shaders with brushed/hammered **anisotropic roughness**, crisp **cubemap/environment reflections**, and warm edge tarnish in crevices.
* **Ceramics, Glass & Liquids:** Low-roughness (`~0.05–0.15`) **clearcoat** shaders on glazed pottery and blown glass. Glass bottles and jars feature **refraction, Fresnel edge highlights**, and sloshing emissive liquid responding to movement inertia.
* **Cloth, Leather & Stone:** Micro-fuzz **sheen shaders** on velvet/burlap fabrics; stitched leather with warm specular roll-off; damp cobblestone near fountains and puddles with **wetness roughness modulation** producing mirror-like sky reflections.

### C. Lighting, Shadows & Post-Processing
* **Golden-Hour Key Light:** Angled warm directional sunlight (`~4200K–5200K`) driving soft **cascaded shadows** with cool-tinted sky bounce (`#4A6FA5`–`#6E7FA8`) in shadow troughs—no crushed pure-black shadows.
* **Global Illumination (GI):** Rich indirect color bounce (red awnings casting warm pink light onto plaster walls; mossy stones tinting the underside of wooden crates).
* **Local Dynamic Lights:** Flickering point lights inside street lanterns, blacksmith forges, and hearth fireplaces casting warm moving specular streaks across passing Hunters and weapons.
* **Post-Processing Stack:** Subtle **ACES Filmic tone mapping**, selective **soft bloom** on emissives/sun glints, grounded **ambient occlusion (AO)** beneath every static and player-locked prop, and drifting **god rays / dust motes**.

---

## 3. Weapons, Skins & Gunplay Feel (*CS2* Craft × Practical *CoD* Roster)

Rather than bloating the arsenal with dozens of redundant firearms, the game launches with a **tight, practical 5-archetype Hunter loadout** (classic CoD Prop Hunt utility), elevated with **Counter-Strike 2–level visual fidelity, tactile gunplay, viewmodel polish, and painted finish systems**.

### A. Practical Launch Roster (5 Archetypes)
| Archetype | Role in Prop Hunt | Handling & Feel |
| :--- | :--- | :--- |
| **Compact SMG (Primary Default)** | All-purpose spy-checking and chasing Tier 3 tiny props. | Fast ADS/hip-fire responsiveness, generous magazine, snappy controlled spray pattern, rapid reload. |
| **Tactical Carbine / Rifle** | Mid-to-long-range precision checks along plaza sightlines and rooftops. | Crisp first-shot accuracy, distinct punchy recoil kick with fast visual recovery, satisfying single-tap rhythm. |
| **Pump / Semi-Auto Shotgun** | Room clearing and punishing clusters of decoys or large Tier 1 props. | Heavy physical recoil, wide readable pellet spread, chunky shell-eject animation, booming acoustic tail. |
| **Sidearm (Pistol)** | Instant backup weapon during chases when the primary runs dry. | Ultra-crisp slide reciprocation, snappy draw animation, high movement speed multiplier. |
| **Melee / Inspection Tool (Knife/Mallet)** | Maximum sprint speed while rotating between rooms + pure *CS2* flex/style. | Rapid draw/twirl animations, stylized chunky silhouette, zero stamina penalty on swing. |

### A2. Recoil
Asked for by Eran on 2026-12-25: recoil is realistic for each weapon, and no gift to Hunters.
* **Climb:** Every weapon climbs in its own way, worked out from the weight of the weapon and what it fires. Ten shots lift the view by about 4° with the MP5, 6° with the M4A1-S, 7° with the Radian Model 1 and 9° with the AK-47. One shell lifts the Remington 870 by 6°, one round the Desert Eagle by 5° and one round the Glock-18 by about 1°.
* **Pattern:** After the first shots an automatic weapon drifts sideways, the same way every time, so that it can be learned. The patterns are our own.
* **Control:** Aiming takes a quarter off. What the player pulls back stays pulled back: the view only comes down as far as nobody has brought it down yet, within half a second after the last shot.
* **Where:** The numbers are in `game/sim/weapons.cpp`, and `game/tests/rules_tests.cpp` holds them.

### A3. Calm and Fast Reloads
Asked for by Eran on 2026-12-26: several reloads for every weapon, a routine one and faster, more dramatic ones for combat.
* **Three each:** a calm one, and two fast ones that take turns and are equally long. The same fast one never comes three times in a row, and everybody sees and hears the same.
* **When:** the game chooses, as soldiers are taught to: calm in a lull, fast in a fight. A Hunter is in one for 4 seconds after they hit a Prop or a decoy, while a flash blinds them and 4 seconds longer, for a moment after they fired half a magazine or more in one go, and all through the Final Frenzy. A few test shots at something suspicious are no fight.
* **No help for Hunters:** it never depends on a Prop that only the game knows about, because a fast reload would give it away.
* **Two modes each:** with a round in the chamber only the magazine changes. An empty gun is made ready to fire as well: on the M4A1-S, the Radian Model 1, the Desert Eagle and the Glock-18 the hand strikes the catch, and the bolt or slide is seen and heard running home. The AK-47 and the MP5 are cocked by their handle.
* **Seconds, calm and fast:** with a round in the chamber MP5 2.15 and 1.5, M4A1-S 2.0 and 1.4, AK-47 2.12 and 1.5, Desert Eagle 1.6 and 1.1, Glock-18 1.6 and 1.1, Radian Model 1 2.0 and 1.4. Empty MP5 3.1 and 2.2, M4A1-S 2.7 and 1.9, AK-47 2.9 and 2.1, Desert Eagle 2.25 and 1.6, Glock-18 2.25 and 1.6, Radian Model 1 2.7 and 1.9. Remington 870, for each shell, 0.55 and 0.4.

### A4. Single Shots and Full Auto
Asked for by Eran on 2026-12-26 for the Glock-18 and the Radian Model 1.
* **Key:** `B`, or `L1` on a controller, turns the selector of a weapon that has one. It takes 0.3 seconds, in which the weapon cannot fire, and it does not work during a reload.
* **Start:** every round begins with single shots. Each weapon remembers its own selector until the round ends.
* **Single shots:** one for each press, as fast as the finger is, up to the weapon's limit. They stay easy to hold.
* **Full auto:** the same rounds much faster, so the view climbs and the shots spread. It is for what is close.
* **On screen:** one bullet beside the ammunition for single shots, three for full auto. After every change the words and the key show for a moment.

### B. *CS2*-Level Gunplay & Viewmodel Polish
* **Dedicated First-Person Inspect (`F` / D-Pad):** Every weapon and melee tool features bespoke, fluid **inspect animations**—tilting the receiver into the sunlight, spinning the blade/hammer, pulling back slightly on the bolt/slide, and letting **light roll dynamically across metallic engravings and painted art**.
* **Show inspection:** An extra beside the usual inspection. Pressing inspect twice opens the weapon up the way the real one comes apart, handled rough and fast, like a soldier does: the M4A1-S is broken open at its front pin, shows its inside, and has its bolt yanked back and slammed home. A shot, a reload or a step cuts it short. An empty weapon is only turned over.
* **Dynamic Lighting on Viewmodels:** First-person weapons react seamlessly to world lighting—stepping from a shaded alley into golden-hour sunlight flashes crisp specular highlights across the barrel, polymer grain, and painted decals.
* **Tactile Feedback Loop:**
  * **Muzzle Flash & Smoke:** Brief, punchy stylized muzzle bloom paired with curling wisps of translucent gunsmoke rising from the barrel after sustained bursts.
  * **Physical Brass Ejection:** Ejected shell casings spin through the air, bounce off nearby walls/cobblestones with **surface-aware metallic clinks**, and briefly rest on the ground.
  * **Reload Choreography:** Tactile magazine drops, crisp slide/bolt slaps, and subtle **viewmodel inertia** (gentle lag/sway on rapid camera flicks and landings).
  * **Crosshair Clarity:** Clean, customizable dynamic or static crosshair with subtle hit-confirmation ticks that differentiate between *world props*, *decoys*, and *living Props*.

### C. Weapon Skin & Finish Taxonomy (*CS2*-Inspired, Stylized PBR)
Weapons blend our chunky *Supercell*-beveled geometry with *CS2*'s celebrated **material-driven finish architecture**, ensuring every skin feels physically manufactured rather than pasted on like a flat sticker:

1. **Custom Paint Job (Hand-Painted Murals):** Rich, bold illustrated artwork wrapped cleanly over the receiver and stock (e.g., vibrant dragon motifs, playful cartoon skulls, Mediterranean tile mosaics, clockwork blueprints, nautical sea monsters) with satin-to-gloss clearcoat over painted brush textures.
2. **Anodized & Candy Coat:** High-gloss translucent metallic paints sprayed over brushed aluminum or chrome (rich sapphire blues, ruby reds, emerald greens, sunset fades) producing intense moving reflections under golden-hour light.
3. **Pearlescent / Iridescent (Shift Finishes):** Multi-tone finishes that subtly shift hue (e.g., magenta-to-cyan or gold-to-emerald) as the player turns or runs the Inspect animation.
4. **Patina & Case-Hardened Style:** Heat-treated, acid-etched, or tarnished metal surfaces where unique pattern seeds shift patches of electric blue, warm bronze, hammered brass, and oxidized copper across the weapon.
5. **Gunsmith & Engraved:** Bare sculpted metals paired with ornate filigreed brass/gold inlays, dark oiled walnut grips, and deep engraved normal maps that catch rim lighting from every angle.
6. **Hydrographic & Stylized Camo:** Layered matte patterns (geometric splits, playful halftone dots, subtle graffiti tags) applied with crisp edge masking so rubberized grips and iron sights stay distinct.

### D. Surface Wear & Condition Tiers
Instead of ugly muddy noise, wear is artistically sculpted along **high-friction beveled edges, rivets, and grips**:
* **Factory New:** Mirror-clean clearcoat, vibrant saturated paints, spotless engraved gold/brass.
* **Minimal Wear:** Tiny micro-scratches along sharp sight edges and faint handling sheen on grips.
* **Field-Tested:** Noticeable chipped paint along receiver corners revealing raw brushed steel underneath; subtle warm patina.
* **Well-Worn / Battle-Scarred:** Characterful heavy edge wear, faded sun-bleached colors, dark barrel soot near the muzzle, and deepened crevice dirt—preserving strong silhouette readability.

---

## 4. Physics, Collision & Simulation Specifications

Physics must balance **playful toy-like responsiveness** with **predictable, fair competitive hit registration**.

### A. Prop Movement, Gravity & Surface Alignment
* **Locomotion Physics:** Arcade-tuned rigid-body character controller with snappy ground acceleration, mild air-control for expressive hops, and automatic **step-up clearance** over low lips (cobblestone curbs, rugs, door thresholds) so tiny props never snag on micro-geometry.
* **Slope & Normal Alignment (`Lock` Mode):** When a Prop locks onto a ramp, staircase, or sloped roof, its vertical axis smoothly interpolates (`lerp`) to match the **underlying surface normal** while seating the base of its bounding box flush against the floor to prevent visible floating or clipping.
* **Freezing in Mid-Air:** Asked for by Eran on 2026-12-25: as in *Call of Duty*, a Prop may lock wherever it is, also in the middle of a jump. It hangs there until it lets go, and then falls. It can do so once in each jump, and only where Hunters can see and shoot it, which `tools/map_check` proves for every spot of every map.
* **Bouncy Jump Feel:** Jumping applies crisp upward impulse paired with visual **squash-and-stretch deformation** (`Y-axis` stretch on launch, brief horizontal squash on landing) decoupled from the underlying collision hull so physics remain rock-solid.

### A2. Hunter Slide
Asked for by Eran on 2026-12-25: Hunters slide as in *Call of Duty*, and both the animation and the physics look realistic. Props cannot slide.
* **In and out:** Only out of a run (`C`, or the right face button on a controller). It ends by itself once it is slower than a fast walk, or sooner with a second press, by pulling back or by jumping out of it. Asked for in the air, it begins on landing.
* **Speed:** The body goes down and gains a little speed, from 6.6 to 7.1 m/s with a primary weapon, then clothes and boots rub it away: about 4.9 metres in 0.87 seconds on flat ground. Downhill goes further and faster, uphill less far. The edges of stairs give nothing back.
* **Control:** It goes where the body was going. The player looks around freely, steers only a little (40° in a second), and may shoot, aim and reload.
* **Fairness:** One slide after another is slower than running. The eye comes down from 1.62 to 0.80 metres in a quarter of a second, and the body that bumps into things to 1.25, so a Hunter can slide under a table. Whoever ends up under something low stays crouched there.
* **Where:** Every number is in `game/sim/slide.h`, and `game/tests/slide_tests.cpp` holds the rules to them.

### A3. Two Ways to Sprint
Asked for by Eran on 2026-12-25: with a long weapon Hunters sprint in one of two ways, so that not everyone runs alike. Either the weapon stays low across the body in both hands, or it stands upright beside the head in the right hand while the left arm swings, as tactical training teaches it. The game chooses anew each time a Hunter sets off, never the same way three times in a row, and it changes nothing about speed or aim.

### A4. Crouch
Asked for by Eran on 2026-12-25: Hunters crouch, and it flows with the slide as in *Call of Duty*. Props cannot crouch.
* **One button:** `C`, or the right face button on a controller. In a run it starts a slide, otherwise the Hunter crouches. Pressed again, the Hunter stands up. Held for longer, the crouch lasts as long as the button is down.
* **Out of a slide:** A slide that runs out ends on one knee, or in the run if the player keeps running. Running and jumping stand the Hunter up.
* **What it is for:** The eye comes down from 1.62 to 1.10 metres, the body to 1.25, so a crouched Hunter fits under tables and stays down while there is something overhead. Walking is about half as fast and much quieter, and the weapon is steadier.

### A5. Running and Stamina
Asked for by Eran on 2026-12-25: nobody runs forever, and nobody has to hold a key for it.
* **Two ways to run:** Hold `Shift`, or press it twice quickly and keep running until the next press. On a controller one press is enough until the stick is let go.
* **Stamina:** Six seconds of running use it up. Whoever runs out is winded and walks until half of it is back, 2.5 seconds later. Five seconds of rest bring back all of it. It is the same for Hunters and Props.
* **Sign:** A thin line under the player's panel shows it, and fades when there is nothing to tell.
* **Where:** The numbers for both are in `game/sim/stance.h`, and `game/tests/slide_tests.cpp` holds them.

### B. Hitboxes, Hurtboxes & Fairness Rules
* **Strict Visual-to-Hitbox Parity:** Living Props share the **exact simplified bounding capsule/box** derived from their current prop mesh—no hidden oversized invisible walls and no impossibly un-hittable paper-thin gaps.
* **Anti-Clipping Clearance Check:** Morphing into a larger Tier 1 prop near a wall automatically runs a **soft push-out resolution** so the Prop shifts cleanly into available space rather than getting wedged inside static geometry or peeking illegally through thin walls.
* **Decoy Collision Parity:** Decoys match the exact physical mass-feel, grounded shadows, and ambient occlusion of real Props, distinguishing themselves only upon destruction or close visual scrutiny.

### C. Environmental & Micro-Physics
* **Dynamic Secondary Clutter:** Loose world dressing—apples, coins, empty mugs, autumn leaves, scattered pebbles—uses lightweight **local rigid-body physics** that scatter playfully when bumped by sprinting Hunters, fleeing Props, or shotgun blasts.
* **Destruction & Debris:** When a living Prop is eliminated, it bursts into **material-matched stylized physical debris** (splintering wood planks, shattering ceramic shards, clattering brass gears) that bounce briefly before fading cleanly.
* **Liquid & Cloth Reactivity:** Puddles spawn glossy specular splash rings scaled to entity velocity/weight; hanging tavern banners, awnings, and fishing nets sway organically with wind impulses and character brushes.
* **Ragdoll & Knockback Impulse:** Final lethal shots impart a brief, comical **directional knockback impulse** to the Prop's debris or the Hunter's trophy pop, maximizing impact satisfaction.

---

## 5. Map Roster & Unique Prop Taxonomies

Every map features **multi-tier verticality, tight choke loops, clean sightlines, and rich natural clutter** across 3 tactical prop tiers.

### Map 1: Sunlit Mediterranean Village Plaza
* **Atmosphere:** Warm terracotta roofs, striped canvas awnings, cobblestone alleys, a reflective central stone fountain, flower stalls, and glowing brass wall lanterns.
* **Tier 1 (Large):** Wooden market cart, giant wine barrel, striped awning pole, decorative stone fountain planter, stacked hay bale, oak dining table.
* **Tier 2 (Medium):** Terracotta amphora vase, wooden bread crate, wicker laundry basket, potted olive/citrus tree, wooden tavern chair, copper washbasin.
* **Tier 3 (Tiny):** Cheese wheel, loaf of rustic bread, brass hand bell, glass olive oil bottle, folded ceramic plate, watering can, cluster of terracotta roof tiles.

### Map 2: The Clockwork Toy Workshop
* **Atmosphere:** Oversized sunlit attic overflowing with warm oak workbenches, giant rotating brass gears, spilled paint buckets, velvet cushions, and god rays slicing through arched windows.
* **Tier 1 (Large):** Giant wooden rocking horse, stacked steamer trunk, brass gear housing, wooden easel, plush velvet armchair, giant toolbox.
* **Tier 2 (Medium):** Paint bucket with glossy dripped lid, stack of hardcover spellbooks, wooden toy train car, lantern cage, wooden nutcracker figurine, sewing mannequin.
* **Tier 3 (Tiny):** Rubber duck, oversized brass wind-up key, glass inkwell, wooden spinning top, magnifying glass, coiled spool of thread, paintbrush resting in a jar.

### Map 3: Golden-Hour Harbor Tavern & Pier
* **Atmosphere:** Creaking salt-weathered timber planks, shimmering water reflections beneath the pier, swaying fishing nets, warm amber tavern windows, and billowing sea breeze.
* **Tier 1 (Large):** Iron ship anchor, oak rum cask, wooden rowboat hull (propped dry), large fishing crate, cannon on timber carriage, stacked lobster traps.
* **Tier 2 (Medium):** Coiled hemp rope, red-and-white life buoy, wooden treasure chest, brass porthole lantern, wooden oar, fishmonger's ice bucket.
* **Tier 3 (Tiny):** Glass message-in-a-bottle, cast-iron frying pan, brass compass, ceramic grog mug, folded sailor's cap, glass fishing float, miniature wooden ship-in-a-bottle.

---

## 6. Elite Audio Design Specification

Audio is **half the game** in Prop Hunt. Every sound must feel crisp, tactile, spatialized, and unmistakably readable.

### A. 3D Spatialization & Acoustic Occlusion
* **True 3D Attenuation:** Whistles, footsteps, morphs, reloads, and weapon fire use distance-based roll-off with **smooth low-pass filter occlusion** through walls and ceilings so sharp Hunters can pinpoint whether a sound came from *behind a wall*, *upstairs*, or *right next to them*.
* **Surface-Aware Reverb Zones:** Dynamic acoustic transitions between **Open Plaza** (short, airy slapback), **Wooden Tavern Interior** (warm, boxy resonance), **Stone Alley/Cellar** (tight stone echo), and **Clockwork Attic** (subtle wooden creaks and distant tick-tock ambiance).

### B. Whistle Design (Signature Readability)
* **Curated Variety:** Each map/prop family draws from a bank of **~8–12 varied whistles** (short cheeky bird calls, tiny slide-whistles, muffled coughs, squeaky toy chirps, hollow wooden knocks).
* **Anti-Fatigue Modulation:** Subtle real-time pitch shifting (`±3–6%`) and dynamic layering keep whistles fresh across long sessions while preserving crystal-clear directional positioning.

### C. Velocity & Material-Driven Foley
* **Material-Specific Impact Layers:**
  * **Wood:** Hollow *thock* + tiny splinter crackle.
  * **Metal / Brass:** Bright resonant *clang/ping* with metallic ring-out.
  * **Ceramic / Glass:** Crisp *tink* on glance, juicy *shatter* on destruction.
  * **Fabric / Hay:** Muffled *thump* + soft rustle.
* **Prop Hit Confirmation:** Hitting a *living* Prop layers a satisfying **comical rubbery "squeak" or bright wooden chime + crisp hitmarker tick** over the material sound for immediate feedback clarity.
* **Weight-Scaled Movement Foley:** Rapid patter for tiny props; resonant rumble and thud for heavy barrels; unique layers across cobblestone, wood piers, rugs, and puddles.
* **Weapon Audio Craft:** Multi-layered gunshots (mechanical bolt transient + punchy low-end body + exterior/interior tail reverb) paired with tactile reload clicks and spinning brass casing clinks.

### D. Adaptive Music & Tension Mixing
* **Sidechain Ducking:** During **Whistle Windows** and **Final Frenzy**, ambient beds subtly duck (`~-4dB to -6dB`) so whistling Props cut cleanly through the mix.
* **Dynamic Stems:**
  * *Hiding Phase:* Sneaky pizzicato strings and wooden marimba.
  * *Active Hunt:* Light rhythmic percussion ticking beneath world ambiance.
  * *Chase State:* Dynamic brass and snare hits swell when a damaged Prop flees nearby.
  * *Final 30s:* High-energy orchestral percussion ramp until round end.

---

## 7. Game Feel ("Juice") & VFX Polish
* **Morph / Swap Feedback:** Chunky cel-soft smoke puff, radial sparkles, and bouncy squash-and-stretch overshoot (`~0.85 → 1.12 → 1.0`).
* **Decoy Dissolution:** Pops in a burst of **confetti, glitter, and comic stars** accompanied by a playful spring/boing audio sting.
* **Diegetic Damage Feedback:** Damaged Props visibly rattle, emit material-matched chips/droplets, and flash a brief warm emissive hit rim before settling.
* **Environmental Grounding:** Splash rings in puddles, parted grass blades, and soft color-matched landing dust rings.

---

## 8. Visual Inspiration & Direct Reference Links

### ArtStation — Stylized PBR Dioramas, Lighting & Materials
* **[Old City Street - Stylized PBR Diorama (ArtStation)](https://www.artstation.com/artwork/bg482G)** — Hand-painted stylized PBR materials, rounded cobblestone, sculpted doors, mossy seams, and warm architectural lighting aligned with the *Sunlit Mediterranean Village Plaza*.
* **[Old Desk | Stylized PBR Diorama (ArtStation)](https://www.artstation.com/artwork/2qBnxK)** — Clustered small-to-medium props (books, candles, wood furniture, glass/crystals) with warm lighting and bevel-heavy silhouettes ideal for the *Clockwork Toy Workshop*.
* **[Stylized Snow Globe - Lowpoly Diorama by Adrian Kellman (ArtStation)](https://adriankellman.artstation.com/projects/Bk8Dn6?album_id=10262647)** — Inspired by *Psychonauts 2* and *Spyro Reignited*, demonstrating clean stylized PBR proportions and vibrant, cozy diorama lighting.
* **[Stylized PBR Textures Bundle (ArtStation Marketplace)](https://www.artstation.com/marketplace/p/eW0K/stylized-pbr-textures-bundle)** — Material breakdown reference sheets showing how stylized wood, metal, brick, and stone separate albedo, roughness, normal, and metallic maps.

### Dribbble — Supercell-Style Characters, Glossy Shading & UI
* **[Supercell Design & Art Inspiration Feed (Dribbble)](https://dribbble.com/tags/supercell)** — Direct collection of *Clash of Clans*, *Clash Royale*, and *Brawl Stars* style characters, icons, and expressive chunky silhouettes.
* **[Supercell-Style Game UI Study by Negi Design (Dribbble)](https://dribbble.com/shots/27488104-Supercell-Style-Game-UI-Study-From-Negi-Design)** — Benchmark for bold, rounded button shapes, chunky typography, high-contrast outlines, and glossy highlights for HUD and lobby menus.
* **[3D Game Character Design Showcase (Dribbble)](https://dribbble.com/search/game-character-3d)** — Curated gallery of stylized 3D characters showcasing smooth skin shading, crisp rim lighting, and chunky gear proportions.

### Community Resource Thread
* **[Stylized Environment Design & Art Resources (r/conceptart)](https://www.reddit.com/r/conceptart/comments/17reknl/any_resources_for_stylized_environment_designart/)** — Breakdown thread for environment art direction, prop readability, and cohesive stylized world-building.

### Benchmark Games to Study
* ***Clash of Clans* / *Squad Busters*:** Skin SSS, chunky beveled silhouettes, crisp rim lighting.
* ***Counter-Strike 2*:** Dynamic weapon lighting, inspect choreography, anodized/pearlescent/patina finish architecture, and crisp audio/recoil feedback.
* ***Luigi's Mansion 3*:** Tactile, touchable materials and lively environmental physics.
* ***Overcooked! 2*:** Instant readability and sunlit miniature diorama charm.
* ***Call of Duty: Modern Warfare* (Prop Hunt):** Classic round cadence, whistle pressure, decoy/flashbang mind games.
