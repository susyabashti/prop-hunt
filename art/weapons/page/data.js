// The roster and the finishes. Colours are sRGB hex. The game reads the same definitions.
// A focus is what the eye should land on: the main panel of a weapon (millimetres from its centre, and
// panel height), and the face or word in a piece of art. Art is scaled and moved so the two meet.
export const ZONES = ['body', 'furniture', 'magazine', 'grip', 'steel', 'dark', 'accent', 'bright', 'copper', 'bare'];
export const GLOVE_ZONES = ['main', 'panel', 'pad', 'trim', 'lining', 'metal', 'thread', 'skin', 'nail'];

// Materials a zone can be made of: [kind, colour]
const steel = '#b9bcc2', iron = '#4b4a50', brass = '#e2a93b';
const BRIGHT = ['steel', '#a9a7a4'], COPPER = ['brass', '#b8683f'];
export const SPARE = { bright: BRIGHT, copper: COPPER, bare: BRIGHT };  // for weapons that do not say
const DARK = ['dark', '#1c1718'], BRASS = ['brass', brass], STEEL = ['steel', steel], BLUED = ['steel', '#9a9da8'];

export const WEAPONS = [
  { id: 'mp5', length: 699, beat: .077, name: 'MP5', slot: 'Compact SMG', use: 'Default primary', role: 'Checks everything and chases tiny props.',
    feel: 'Fast on target, small neat spray, 30 rounds.',
    look: 'Folded sheet-steel body with its weld lines, drum rear sight, hooded front sight, cocking handle on the left.',
    works: 'The thumb pushes the paddle and the magazine is changed. When it is empty, the hand locks the handle back first, and at the end a slap from above drops the bolt home.',
    stock: { body: ['phosphate', '#5a5b60'], furniture: ['polymer', '#303134'], magazine: ['phosphate', '#505157'], grip: ['polymer', '#303134'], steel: ['phosphate', '#56575c'], dark: DARK, accent: ['brass', '#c98a3a'] }, focus: { x: 25, y: 70, h: 60 }, art: { w: 700, x: 0, y: 40 } },
  { id: 'm4a1-s', length: 909, beat: .1, name: 'M4A1-S', slot: 'Tactical carbine', use: 'Quiet and precise', role: 'Long looks across the plaza without giving away where you are.',
    feel: 'Accurate first shot, punchy kick that settles fast, soft suppressed crack.',
    look: 'Carry handle with its sight wheels, ribbed handguard, open dust cover with the bolt behind it, long suppressor.',
    works: 'The old magazine falls out by itself. The new one gets a push and a tug. When it is empty, the bolt stands open until the palm strikes the catch. No flash, only smoke.',
    stock: { body: ['anodized', '#55575c'], furniture: ['polymer', '#303134'], magazine: ['anodized', '#7a7e84'], grip: ['polymer', '#2d2d30'], steel: ['phosphate', '#4d4e53'], dark: DARK, accent: ['brass', '#c98a3a'] }, focus: { x: -177, y: 42, h: 75 }, art: { w: 820, x: 30, y: 30 }, upper: 43, rear: -268 },
  { id: 'radian-model-1', length: 852, beat: .09, name: 'Radian Model 1', slot: 'Tactical rifle', use: 'Fast and precise', role: 'Single shots at range, or a switch to full auto up close.',
    feel: 'Flat, sharp kick. One key swaps single shots and full auto.',
    look: 'Billet receivers and long skeleton handguard in matte Radian Brown, black polymer stock, grip and windowed magazine, two-prong flash hider.',
    works: 'The old magazine falls out by itself. The new one gets a push and a tug. When it is empty, the bolt stands open until the thumb strikes the catch.',
    stock: { body: ['anodized', '#67655d'], furniture: ['polymer', '#212a31'], magazine: ['polymer', '#1f282f'], grip: ['polymer', '#1f282f'], steel: ['anodized', '#24282c'], dark: ['dark', '#0d0d0e'], accent: ['brass', '#efd795'], bright: ['phosphate', '#a9b0b9'], copper: ['anodized', '#737a84'] }, focus: { x: -55, y: 165, h: 62 }, art: { w: 800, x: 10, y: 130 }, upper: 60, rear: -240 },
  { id: 'ak-47', length: 891, beat: .1, name: 'AK-47', slot: 'Tactical rifle', use: 'Loud and heavy', role: 'The same job as the M4A1-S for players who want more punch.',
    feel: 'Strong upward kick, slower rhythm, big satisfying single taps.',
    look: 'Rivets and pressed dimples in the stamped steel, laminated wood, chequered grip, long safety lever.',
    works: 'The magazine rocks out and back in on its front edge. When it is empty, the rifle rolls onto its side, and the left hand comes over the top, tears the bolt handle back and lets it snap.',
    stock: { body: ['blued', '#605d5c'], furniture: ['laminate', '#96552a'], magazine: ['blued', '#62666f'], grip: ['bakelite', '#5e2814'], steel: ['blued', '#5b5958'], dark: DARK, accent: ['brass', '#c98a3a'] }, focus: { x: -42, y: 84, h: 72 }, art: { w: 800, x: 0, y: 32 } },
  { id: 'remington-870', length: 978, beat: .882, single: true, name: 'Remington 870', slot: 'Pump shotgun', use: 'Room clearer', role: 'Clears rooms and punishes stacks of decoys and large props.',
    feel: 'Heavy shove, wide readable spread, a pump and a tumbling red shell after every shot.',
    look: 'Machined receiver, twin action bars, grooved walnut fore-end, vented rubber butt pad.',
    works: 'Shells go in one at a time from below. An empty gun gets its first one through the open port on its side and can fire at once. Every shot is pumped by hand and throws a red hull.',
    stock: { body: ['blued', '#67656a'], furniture: ['walnut', '#9a5a30'], magazine: ['blued', '#5b5958'], grip: ['rubber', '#2c2624'], steel: ['blued', '#5f5d62'], dark: DARK, accent: ['brass', '#d9a045'], bright: ['steel', '#c0bdb8'], copper: ['polymer', '#a3231c'] }, focus: { x: -32, y: 50, h: 62 }, art: { w: 720, x: 0, y: -30 } },
  { id: 'desert-eagle', length: 272, beat: .231, single: true, name: 'Desert Eagle', slot: 'Sidearm', use: 'Backup', role: 'The instant backup when your primary runs dry mid-chase.',
    feel: 'Snappy draw, a big slide that slams back and returns, fast feet while held.',
    look: 'Slab-sided slide with slanted finger grooves, ridge along the barrel, exposed hammer, safety on both sides.',
    works: 'The slide slams back and cocks the hammer. The old magazine falls out by itself. After the last round the slide stays open, until the thumb presses the catch.',
    stock: { body: ['steel', '#b2b4b8'], furniture: ['polymer', '#2b2b2e'], magazine: ['blued', '#6a6a70'], grip: ['rubber', '#27272a'], steel: ['steel', '#a4a6ab'], dark: ['phosphate', '#2e2e31'], accent: ['brass', '#c99a45'] }, focus: { x: -25, y: 42, h: 74 }, art: { w: 400, x: 20, y: 40 } },
  { id: 'glock-18', length: 204, beat: .05, name: 'Glock-18', slot: 'Sidearm', use: 'Backup', role: 'A light sidearm that can spray when the rifle runs dry.',
    feel: 'Very quick to draw, single shots or a fast spray, 19 rounds.',
    look: 'Flat black slide on a black polymer frame with finger grooves, a light rail, and the selector at the back of the slide.',
    works: 'The thumb drops the magazine. After the last round the slide stays open until the thumb presses the slide stop. The selector switches between single shots and full auto.',
    stock: { body: ['anodized', '#2e333b'], furniture: ['polymer', '#282e36'], magazine: ['polymer', '#262b33'], grip: ['polymer', '#282e36'], steel: ['anodized', '#454c57'], dark: ['polymer', '#04050a'], accent: ['brass', '#c99a45'], bright: ['polymer', '#e9e7df'] }, focus: { x: 40, y: 8, h: 40 }, art: { w: 330, x: 30, y: 20 } },
  { id: 'karambit', length: 184, beat: .48, name: 'Karambit', slot: 'Melee', use: 'Knife', role: 'Top sprint speed between rooms, and the best thing to show off.',
    feel: 'Quick, light slashes. Swinging never slows you down.',
    look: 'Hollow-ground claw blade, full steel tang, milled scales with pins, thumb notches, finger ring.',
    works: 'It whirls on the index finger when drawn and inspected, and slashes across the view.',
    stock: { body: ['steel', '#b4b6bb'], furniture: ['polymer', '#2f2b30'], magazine: STEEL, grip: ['nylon', '#2b2d2c'], steel: ['blued', '#6d6c70'], dark: DARK, accent: ['polymer', '#a3331f'] }, focus: { x: 20, y: 34, h: 48 }, art: { w: 330, x: 40, y: 70 } },
  { id: 'mallet', length: 329, beat: .8, name: 'Workshop mallet', slot: 'Melee', use: 'Inspection tool', role: 'Same speed as the knife. Tap a suspicious barrel and listen.',
    feel: 'A heavier swing with a hollow knock on wood.',
    look: 'Turned walnut head, cast brass bands, faces of rolled rawhide, leather strip wound round a hickory handle.',
    works: 'A short swing from the elbow, and a toss and catch while you inspect it.',
    stock: { body: ['hide', '#a9744a'], furniture: ['walnut', '#8d5530'], magazine: ['walnut', '#a87442'], grip: ['hide', '#5d3421'], steel: ['blued', '#8a8784'], dark: DARK, accent: ['brass', '#c59643'] }, focus: { x: 0, y: 120, h: 80 }, art: { w: 330, x: 0, y: 150 }, whole: true },
];

const BLACK = ['polymer', '#2b2830'], WALNUT = ['walnut', '#8a4a28'], CHROME = ['steel', '#d4d6db'];
export const FAMILIES = [
  { id: 'mural', name: 'Custom paint job', line: 'Bold illustrated art, painted by hand and sealed under a gloss coat.',
    light: 'The sun slides over the clear coat while the paint underneath stays put.', covers: 'Body, wood and magazine. Barrel, sights and grip stay bare.' },
  { id: 'candy', name: 'Anodized and candy coat', line: 'See-through colour over brushed metal, polished like a sports car.',
    light: 'Deepens to rich colour at the edges and flares almost white in the sun.', covers: 'All metal. Wood and plastic turn black, small parts turn gold.' },
  { id: 'pearl', name: 'Pearlescent shift', line: 'A finish that is one colour face-on and another at an angle.',
    light: 'Turn it and the colour travels across the weapon.', covers: 'Body, stock and magazine. Trim turns bright chrome.' },
  { id: 'patina', name: 'Patina and case-hardened', line: 'Bare metal coloured by heat, acid or salt air. No two are the same.',
    light: 'Real metal under the colour, so every patch keeps its own shine.', covers: 'All metal. The pattern number moves the patches around.' },
  { id: 'engraved', name: 'Gunsmith and engraved', line: 'Scrollwork cut into the metal and filled with gold, with dark walnut to hold.',
    light: 'The cut edges catch light one after another as it rolls.', covers: 'Metal is engraved. Furniture and grip become oiled walnut.' },
  { id: 'hydro', name: 'Hydrographic and camo', line: 'Matte printed patterns with crisp masked edges.',
    light: 'Stays flat and quiet. The bare metal next to it does the shining.', covers: 'Body, furniture and magazine. Rubber and sights are masked off.' },
];

// Each finish was made for the weapon it is `on`, and is shown there. Which weapons have it in the game is in
// content/rewards/skins.json.
const paint = { cover: ['body', 'furniture', 'magazine'] };
const metal = { cover: ['body', 'magazine'], zones: { furniture: BLACK, grip: BLACK, steel: CHROME, accent: BRASS } };
export const FINISHES = [
  { id: 'kraken', on: 'ak-47', name: "Kraken's Toll", family: 'mural', art: 'kraken', focus: { u: .4525, v: .67, w: 9 }, ...paint, note: 'A nautical sea monster over rolling waves.' },
  { id: 'dragon', on: 'remington-870', name: 'Lantern Dragon', family: 'mural', art: 'dragon', focus: { u: .70, v: .575, w: 6.1 }, ...paint, note: 'A dragon chasing a paper lantern toward the muzzle.' },
  { id: 'tile', on: 'mp5', name: 'Plaza Tile', family: 'mural', art: 'tile', artScale: .72, tile: 1, ...paint, note: 'Glazed Mediterranean tiles with real grout lines.' },
  { id: 'clockmaker', on: 'm4a1-s', name: 'Clockmaker', family: 'mural', art: 'clockmaker', artScale: .8, ...paint, note: 'A blueprint of the toy workshop, brass ink on blue.' },
  { id: 'bonehead', on: 'desert-eagle', name: 'Bonehead', family: 'mural', art: 'bonehead', artScale: .72, ...paint, note: 'Playful cartoon skulls with hats.' },
  { id: 'sapphire', on: 'desert-eagle', name: 'Sapphire', family: 'candy', colors: ['#2f7dff', '#2f7dff', '#2f7dff', '#2f7dff'], ...metal, note: 'Deep blue over brushed aluminium.' },
  { id: 'ruby', on: 'mp5', name: 'Ruby', family: 'candy', colors: ['#ee1c34', '#ee1c34', '#ee1c34', '#ee1c34'], ...metal, note: 'Toffee-apple red.' },
  { id: 'emerald', on: 'ak-47', name: 'Emerald', family: 'candy', colors: ['#12b868', '#12b868', '#12b868', '#12b868'], ...metal, note: 'Bottle green with a bright core.' },
  { id: 'sundown', on: 'm4a1-s', name: 'Sundown Fade', family: 'candy', colors: ['#ffb21f', '#ff4a3a', '#c4249a', '#4a2fd0'], span: [-250, 430], ...metal, cover: ['body', 'magazine', 'steel'], note: 'Gold at the back, violet at the muzzle.' },
  { id: 'nautilus', on: 'mp5', name: 'Nautilus', family: 'pearl', colors: ['#d62fa0', '#7b3ff0', '#12b5d8', '#5ff0e0'], cover: ['body', 'furniture', 'magazine'], zones: { steel: CHROME, grip: BLACK }, note: 'Magenta to cyan.' },
  { id: 'scarab', on: 'ak-47', name: 'Scarab', family: 'pearl', colors: ['#f0a51c', '#a8b81c', '#0f9d58', '#0a6a78'], cover: ['body', 'furniture', 'magazine'], zones: { steel: CHROME, grip: BLACK }, note: 'Gold to emerald, like a beetle shell.' },
  { id: 'opal', on: 'm4a1-s', name: 'Sea Opal', family: 'pearl', colors: ['#f4e9e4', '#f2b3c8', '#9fd4ee', '#b6f0d0'], cover: ['body', 'furniture', 'magazine'], zones: { steel: ['brass', '#e2a93b'], grip: ['leather', '#8a4b2a'] }, note: 'Milky white with a pastel glow.' },
  // Coloured chrome: the whole metal mirrors, violet that runs to blue and to magenta.
  { id: 'amethyst', on: 'm4a1-s', name: 'Amethyst', family: 'pearl', variant: 1, colors: ['#300ce0', '#6a1efa', '#a040ff', '#da9cff'], cover: ['body', 'grip', 'steel', 'bright'], zones: { furniture: ['anodized', '#20283f'], magazine: ['anodized', '#222a41'], dark: ['anodized', '#1d2439'], accent: ['chrome', '#3a34f0'] }, note: 'Violet mirror chrome with black furniture.' },
  { id: 'quench', on: 'karambit', name: 'Quench Blue', family: 'patina', variant: 0, seeded: true, cover: ['body', 'magazine'], zones: { steel: STEEL, accent: BRASS }, note: 'Case-hardened steel. Blue, violet, bronze and straw.' },
  { id: 'harbor', on: 'desert-eagle', name: 'Harbor Copper', family: 'patina', variant: 1, seeded: true, cover: ['body', 'magazine'], zones: { steel: ['steel', '#8e9096'], accent: ['brass', '#d0703f'] }, note: 'Hammered copper gone green in the sea air.' },
  { id: 'ripple', on: 'karambit', name: 'Ripple Steel', family: 'patina', variant: 2, seeded: true, cover: ['body', 'magazine'], zones: { steel: ['steel', '#6d6f78'], accent: BRASS }, note: 'Folded steel, etched so the layers show.' },
  { id: 'maestro', on: 'remington-870', name: 'Maestro', family: 'engraved', art: 'scroll', artScale: .32, colors: ['#c9ccd2', '#e8ab35'], cover: ['body', 'magazine'], zones: { furniture: WALNUT, grip: WALNUT, steel: CHROME, accent: ['brass', '#f0b83f'] }, note: 'Bright steel, gold scrollwork, walnut.' },
  { id: 'nightwatch', on: 'ak-47', name: 'Night Watch', family: 'engraved', art: 'scroll', artScale: .5, colors: ['#5b6a92', '#f0b03a'], cover: ['body', 'magazine'], zones: { furniture: ['walnut', '#643720'], grip: ['walnut', '#643720'], steel: ['steel', '#5b5f70'], accent: ['brass', '#f0b83f'] }, note: 'Blue-black steel with gold inlay.' },
  { id: 'shard', on: 'm4a1-s', name: 'Shard', family: 'hydro', art: 'shard', artScale: .8, ...paint, note: 'Angular splits in harbour colours.' },
  { id: 'halftone', on: 'mp5', name: 'Halftone Dusk', family: 'hydro', art: 'halftone', artScale: .75, ...paint, note: 'Comic-book dots over a sunset.' },
  { id: 'alleytag', on: 'm4a1-s', name: 'Alley Tag', family: 'hydro', art: 'alleytag', focus: { u: .722, v: .63, w: 6.4 }, flipText: true, ...paint, note: 'Taunts sprayed on a plaster wall.' },
  { id: 'lemon', on: 'glock-18', name: 'Lemon Grove', family: 'hydro', art: 'lemon', artScale: .62, ...paint, note: 'Lemons and blossom, as on an old fruit crate.' },
  { id: 'gelato', on: 'glock-18', name: 'Gelato', family: 'mural', art: 'gelato', artScale: .91, cover: ['body', 'furniture', 'magazine', 'grip'], note: 'Strawberry over cream, in a waffle cone.' },
  { id: 'pomegranate', on: 'glock-18', name: 'Pomegranate', family: 'pearl', variant: 1, colors: ['#a02850', '#ea6a84', '#ffb0a4', '#ffeade'], cover: ['body', 'steel', 'bright'], zones: { furniture: ['anodized', '#2c2328'], grip: ['anodized', '#2c2328'], magazine: ['anodized', '#2c2328'], accent: ['brass', '#f0b083'] }, note: 'Mirror chrome from deep red to rose, on a dark frame.' },
  { id: 'striker', on: 'mallet', name: 'High Striker', family: 'mural', art: 'striker', focus: { u: .3125, v: .5, w: 3.5 }, ...paint, note: 'The tower of a fairground strength game.' },
  { id: 'marquetry', on: 'mallet', name: 'Marquetry', family: 'mural', art: 'marquetry', artScale: .8, ...paint, note: 'Cubes laid from three woods, under varnish.' },
  { id: 'abalone', on: 'mallet', name: 'Abalone', family: 'pearl', colors: ['#16a58c', '#2f74d8', '#c85bb4', '#9df0c0'], cover: ['body', 'furniture', 'magazine'], zones: { steel: CHROME, grip: ['hide', '#33261f'] }, note: 'Sea-green shell with blue and pink in it.' },
  { id: 'contour', on: 'radian-model-1', name: 'High Country', family: 'hydro', art: 'contour', artScale: .7, ...paint, note: 'A walking map of the hills, every height in its own colour.' },
  { id: 'storm', on: 'radian-model-1', name: 'Thunderhead', family: 'mural', art: 'storm', focus: { u: .42, v: .60, w: 8.6 }, ...paint, note: 'Forked lightning between heaped clouds.' },
  { id: 'glacier', on: 'radian-model-1', name: 'Glacier', family: 'pearl', colors: ['#0a3f78', '#1298cc', '#86e6ee', '#f4ffff'], cover: ['body', 'furniture', 'magazine'], zones: { steel: CHROME, grip: ['polymer', '#1b2733'], accent: ['chrome', '#bfe9f2'] }, note: 'Old ice: white where it is thin, deep blue in the cracks.' },
  { id: 'plaid', on: 'remington-870', name: 'Lumberjack', family: 'hydro', art: 'plaid', artScale: .62, ...paint, note: 'Red and black buffalo check, woven two over two.' },
  { id: 'forager', on: 'remington-870', name: 'Forager', family: 'mural', art: 'forager', artScale: .5, ...paint, note: 'Mushrooms, ferns and acorns from a field guide.' },
  { id: 'forge', on: 'karambit', name: 'Forge Glow', family: 'pearl', variant: 1, colors: ['#4a0705', '#c9240a', '#ff7a18', '#ffdf9a'], cover: ['body', 'magazine'], zones: { steel: ['steel', '#3a3335'], accent: BRASS }, note: 'Mirror chrome in the colours of a blade fresh from the fire.' },
];

export const WEAR = [
  { id: 'new', name: 'Factory New', at: .02, range: '0.00 to 0.07', text: 'Mirror-clean gloss, full colour, spotless gold.' },
  { id: 'minimal', name: 'Minimal Wear', at: .12, range: '0.07 to 0.15', text: 'Hairline scratches on sharp edges, a faint shine where hands go.' },
  { id: 'field', name: 'Field-Tested', at: .34, range: '0.15 to 0.45', text: 'Paint chipped off the corners down to brushed steel, first warm tarnish.' },
  { id: 'scarred', name: 'Battle-Scarred', at: .86, range: '0.45 to 1.00', text: 'Edges worn wide open, sun-faded colour, soot at the muzzle, dirt in the creases.' },
];

// Gloves. Three cuts, each with its own plain look, and a skin per finish family. They share the wear tiers.
const CHROMED = ['chrome', '#a9abb0'], GOLD = ['brass', '#e0ab45'], INK = ['nylon', '#1d1b20'];
// The Hunters as first person shows them. skin and nail colour whatever a glove leaves bare. own: the pair a
// Hunter wears until the player equips another. breadth: how broad the hands are, from 0 (as modelled) to 1.
// Sleeves and forearms are finished pictures, see hands/arm.py.
const leather = (main, panel, thread) => ({ main: ['hide', main], panel: ['hide', panel], pad: ['suede', panel], trim: ['hide', panel], lining: ['suede', '#a98a64'], metal: ['brass', '#b08a48'], thread: ['thread', thread] });
export const HUNTERS = [
  { id: 'marshal', name: 'The Marshal', breadth: .75, skin: ['skin', '#d29c76'], nail: ['nail', '#d9a78c'], own: { id: 'own-marshal', model: 'work', name: 'Ranch leathers', stock: leather('#7a5230', '#6a4427', '#b99b6d'), note: 'Brown work gloves, a cotton sleeve pushed up and turned back once, fine hair on the arm.' } },
  { id: 'nonna', name: 'Nonna', breadth: .2, skin: ['skin', '#ebb28b'], nail: ['nail', '#e6b9a6'], own: { id: 'own-nonna', model: 'rubber', name: 'Washing-up gloves', stock: { ...leather('#dba324', '#c98f1c', '#dba324'), main: ['rubber', '#dba324'], lining: ['suede', '#d9c48c'] }, note: 'Yellow rubber up to the middle of the arm, with a grip on the palm. Freckles above it.' } },
  { id: 'tinker', name: 'The Tinker', breadth: 0, skin: ['skin', '#935b39'], nail: ['nail', '#b98a72'], own: { id: 'own-tinker', model: 'work', name: 'Workbench leathers', stock: leather('#a0632f', '#8a5226', '#dcc08c'), note: 'Tan work gloves, a blue shirt rolled up high, with oil on the cloth.' } },
  { id: 'harbormaster', name: 'The Harbormaster', breadth: 1, skin: ['skin', '#e1a582'], nail: ['nail', '#dba795'], own: { id: 'own-harbormaster', model: 'work', name: 'Rope leathers', stock: leather('#6e4526', '#5f3a20', '#c9ab74'), note: 'Dark leather under a cream cable-knit jumper that comes down over the wrist.' } },
  { id: 'gatecrasher', name: 'The Gatecrasher', breadth: .75, skin: ['skin', '#c98f63'], nail: ['nail', '#c89575'], own: { id: 'own-gatecrasher', model: 'thin', name: 'Gray leather gloves', stock: { ...leather('#716f6c', '#696764', '#3f3d3b'), pad: ['hide', '#696764'], lining: ['suede', '#8d8880'] }, note: 'Thin grey leather with three lines on the back. A watch on the left wrist, a gold bracelet on the right.' } },
  { id: 'detective', name: 'The Detective', breadth: .67, skin: ['skin', '#dca480'], nail: ['nail', '#dbab96'], own: { id: 'own-detective', model: 'studded', name: 'Studded fingerless gloves', stock: { ...leather('#2a2726', '#24211f', '#6f675c'), trim: ['hide', '#1f1c1b'], lining: INK, metal: CHROMED }, note: 'Black leather without fingertips and a steel stud behind each knuckle. Weathered, freckled forearms.' } },
  { id: 'strongman', name: 'The Strongman', breadth: .83, skin: ['skin', '#c0805a'], nail: ['nail', '#bf8a6e'], own: { id: 'own-strongman', model: 'cropped', name: 'Cropped leather gloves', stock: { ...leather('#3d3028', '#352a23', '#8f7c60'), trim: ['hide', '#2f2620'], lining: INK }, note: 'Dark brown leather without fingertips. Strong veins, short dark hair, an iron weight tattooed on the right arm.' } },
  { id: 'lookout', name: 'The Lookout', breadth: .75, skin: ['skin', '#ce8e63'], nail: ['nail', '#cd967a'], own: { id: 'own-lookout', model: 'studded', name: 'Brown studded gloves', stock: { ...leather('#5a452f', '#4e3c2a', '#b39c6e'), trim: ['hide', '#46362a'], lining: INK, metal: CHROMED }, note: 'Brown leather without fingertips, a steel stud behind each knuckle. Sunburnt arms, a pocket compass tattooed on the left one.' } },
  { id: 'blackbeard', name: 'Blackbeard', breadth: .9, skin: ['skin', '#a56b48'], nail: ['nail', '#b38468'], own: { id: 'own-blackbeard', model: 'studded', name: 'Fingerless captain\'s gloves', stock: { ...leather('#1f1b19', '#1b1816', '#8f7c60'), trim: ['hide', '#2b231d'], lining: INK, metal: ['chrome', '#8d8a82'] }, note: 'Black leather without fingertips, pewter studs, and the broad cuff of a sea coat turned back and laced with rawhide.' } },
  { id: 'oldcrow', name: 'Old Crow', breadth: .83, skin: ['skin', '#c39070'], nail: ['nail', '#cb9f86'], own: { id: 'own-oldcrow', model: 'thin', name: 'Worn riding gloves', stock: { ...leather('#4b392b', '#433328', '#7a6450'), pad: ['hide', '#433328'], lining: ['suede', '#6d5540'] }, note: 'Brown leather worn soft by the reins, with three lines sewn on the back, under the heavy herringbone sleeve of a long overcoat.' } },
  { id: 'noname', name: 'No Name', breadth: .75, skin: ['skin', '#c48c66'], nail: ['nail', '#c69a7d'], own: { id: 'own-noname', model: 'cropped', name: 'Fingerless rope gloves', stock: { ...leather('#5d4030', '#513729', '#b08f66'), trim: ['hide', '#4a3226'], lining: ['suede', '#6d5540'] }, note: 'Brown leather without fingertips, sewn with pale thread, under the buttoned cuff of a faded striped shirt.' } },
  { id: 'sniper', name: 'American Sniper', breadth: .75, skin: ['skin', '#cf9a78'], nail: ['nail', '#cf9f89'], own: { id: 'own-sniper', model: 'field', name: 'Brown shooting gloves', stock: { ...leather('#7f684e', '#6b5640', '#beae8c'), pad: ['suede', '#6b5640'], lining: ['suede', '#8d7a60'], metal: ['brass', '#7a6c50'] }, note: 'Brown leather with padded knuckles and a strap at the wrist, under the buttoned cuff of a shirt in a desert pattern of our own.' } },
];
export const GLOVE_CUTS = [
  { id: 'field', name: 'Field glove', line: 'Full leather with padded knuckles, a strap at the wrist and flex ribs on the fingers.', plain: 'Deckhand Black',
    stock: { main: ['hide', '#26211f'], panel: ['hide', '#2f2926'], pad: ['suede', '#2a2523'], trim: ['hide', '#1d1917'], lining: INK, metal: CHROMED, thread: ['thread', '#4a423a'] } },
  { id: 'driver', name: 'Driver glove', line: 'Thin soft leather with punched holes, open knuckles and a snap at the back.', plain: 'Harbour Tan',
    stock: { main: ['hide', '#8a5230'], panel: ['hide', '#6d3e24'], pad: ['suede', '#7b4c2f'], trim: ['hide', '#4a2a19'], lining: ['suede', '#5a3a26'], metal: ['brass', '#c79a4a'], thread: ['thread', '#d9bd8c'] } },
  { id: 'fingerless', name: 'Fingerless glove', line: 'Woven back and suede palm, cut off above the knuckles.', plain: 'Workshop Olive',
    stock: { main: ['nylon', '#4d4a34'], panel: ['hide', '#33291f'], pad: ['suede', '#5a4631'], trim: ['nylon', '#2b271e'], lining: INK, metal: ['chrome', '#8a8a88'], thread: ['thread', '#7d7152'] } },
];
const back = ['main', 'panel'];
export const GLOVES = [
  { id: 'kraken-gloves', cut: 'field', name: 'Kraken\'s Reach', family: 'mural', set: 'kraken', art: 'kraken', artMap: { w: 430, x: 20, y: 0, turn: true }, cover: back,
    zones: { pad: ['suede', '#1c3a40'], trim: ['hide', '#12262c'], metal: GOLD, thread: ['thread', '#e2b35a'] }, note: 'The sea monster from the AK-47, painted across both hands.' },
  { id: 'sapphire-gloves', cut: 'driver', name: 'Sapphire', family: 'candy', set: 'sapphire', colors: ['#1f62f0', '#1f62f0', '#2a7bff', '#2a7bff'], cover: back,
    zones: { pad: ['suede', '#141a33'], trim: ['hide', '#11131f'], lining: ['suede', '#1a2140'], metal: CHROMED, thread: ['thread', '#b9c6e8'] }, note: 'Deep blue patent leather with steel snaps.' },
  { id: 'scarab-gloves', cut: 'field', name: 'Scarab', family: 'pearl', set: 'scarab', colors: ['#f0a51c', '#a8b81c', '#0f9d58', '#0a6a78'], cover: back,
    zones: { pad: ['suede', '#1d2a1e'], trim: ['hide', '#161a14'], metal: GOLD, thread: ['thread', '#c9a240'] }, note: 'Gold that turns to emerald as the hand moves.' },
  { id: 'quench-gloves', cut: 'fingerless', name: 'Quench Blue', family: 'patina', set: 'quench', variant: 0, seeded: true, cover: back,
    zones: { pad: ['suede', '#2b2523'], trim: ['hide', '#1b1a20'], metal: CHROMED, thread: ['thread', '#8b8fa8'] }, note: 'Foil leather in the colours of tempered steel. Every pair is different.' },
  { id: 'maestro-gloves', cut: 'driver', name: 'Maestro', family: 'engraved', set: 'maestro', art: 'scroll', artMap: { w: 190, x: 40, y: 0 }, colors: ['#e8dcc4', '#e0a435'], cover: back,
    zones: { pad: ['suede', '#5d3722'], trim: ['hide', '#4a2b1a'], lining: ['suede', '#7a4d30'], metal: GOLD, thread: ['thread', '#b8893c'] }, note: 'Cream leather pressed with gold leaf scrollwork.' },
  { id: 'shard-gloves', cut: 'fingerless', name: 'Shard', family: 'hydro', set: 'shard', art: 'shard', artMap: { w: 260, x: 40, y: 0 }, cover: back,
    zones: { pad: ['suede', '#2a2a2e'], trim: ['nylon', '#1c1c20'], metal: ['chrome', '#77787c'], thread: ['thread', '#d8cdb8'] }, note: 'Harbour colours printed on hard-wearing cloth.' },
];
