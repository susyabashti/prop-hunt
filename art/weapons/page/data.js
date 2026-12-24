// The roster and the finishes. Colours are sRGB hex. The game reads the same definitions.
// A focus is what the eye should land on: the main panel of a weapon (millimetres from its centre, and
// panel height), and the face or word in a piece of art. Art is scaled and moved so the two meet.
export const ZONES = ['body', 'furniture', 'magazine', 'grip', 'steel', 'dark', 'accent'];

// Materials a zone can be made of: [kind, colour]
const steel = '#b9bcc2', iron = '#4b4a50', brass = '#e2a93b';
const DARK = ['dark', '#1c1718'], BRASS = ['brass', brass], STEEL = ['steel', steel], BLUED = ['steel', '#9a9da8'];

export const WEAPONS = [
  { id: 'mp5', length: 647, name: 'MP5', slot: 'Compact SMG', use: 'Default primary', role: 'Checks everything and chases tiny props.',
    feel: 'Fast on target, small neat spray, quick reload, 30 rounds.',
    keep: 'Curved magazine, drum rear sight, ring front sight, sliding stock.', change: 'Fatter ribbed handguard and grip, shorter stock, one long body.',
    stock: { body: ['coat', '#4b4a50'], furniture: ['polymer', '#2f2b30'], magazine: ['coat', '#3b3a41'], grip: ['polymer', '#2f2b30'], steel: STEEL, dark: DARK, accent: BRASS }, focus: { x: -20, y: 106, h: 60 }, art: { w: 700, x: 0, y: 40 } },
  { id: 'm4a1-s', length: 806, name: 'M4A1-S', slot: 'Tactical carbine', use: 'Quiet and precise', role: 'Long looks across the plaza without giving away where you are.',
    feel: 'Accurate first shot, punchy kick that settles fast, soft suppressed crack.',
    keep: 'Carry handle, triangle front sight, ribbed handguard, long suppressor.', change: 'Short thick barrel, oversized suppressor with a brass collar, chunky open stock.',
    stock: { body: ['coat', '#5a5b58'], furniture: ['polymer', '#35312f'], magazine: ['steel', '#8e9096'], grip: ['polymer', '#35312f'], steel: BLUED, dark: DARK, accent: BRASS }, focus: { x: -177, y: 42, h: 75 }, art: { w: 820, x: 30, y: 30 } },
  { id: 'ak-47', length: 772, name: 'AK-47', slot: 'Tactical rifle', use: 'Loud and heavy', role: 'The same job as the M4A1-S for players who want more punch.',
    feel: 'Strong upward kick, slower rhythm, big satisfying single taps.',
    keep: 'Banana magazine, wooden stock and handguards, long selector lever, gas tube.', change: 'Barrel cut by a third, taller receiver, fat oiled oak instead of thin laminate.',
    stock: { body: ['coat', '#55545b'], furniture: ['wood', '#b5713a'], magazine: ['coat', '#48474e'], grip: ['wood', '#8f4c26'], steel: BLUED, dark: DARK, accent: BRASS }, focus: { x: -38, y: 100, h: 89 }, art: { w: 800, x: 0, y: 32 } },
  { id: 'remington-870', length: 747, name: 'Remington 870', slot: 'Pump shotgun', use: 'Room clearer', role: 'Clears rooms and punishes stacks of decoys and large props.',
    feel: 'Heavy shove, wide readable spread, a pump and a tumbling red shell after every shot.',
    keep: 'Humped receiver, twin tubes, walnut stock with a pistol wrist.', change: 'Short barrel, a pump the size of a bread loaf, brass line at the butt pad.',
    stock: { body: ['coat', '#4e4d55'], furniture: ['wood', '#a85f30'], magazine: ['steel', '#8e9096'], grip: ['rubber', '#7a2a1c'], steel: ['steel', '#7d7f88'], dark: DARK, accent: BRASS }, focus: { x: -32, y: 50, h: 62 }, art: { w: 720, x: 0, y: -30 } },
  { id: 'desert-eagle', length: 320, name: 'Desert Eagle', slot: 'Sidearm', use: 'Backup', role: 'The instant backup when your primary runs dry mid-chase.',
    feel: 'Snappy draw, a big slide that slams back and returns, fast feet while held.',
    keep: 'Slab-sided slide, tall triangular barrel, wide grip.', change: 'Shorter barrel, thicker everything, toothed top rail, brass grip badge.',
    stock: { body: ['steel', '#c3c5ca'], furniture: ['polymer', '#2f2b30'], magazine: ['steel', '#9a9ca3'], grip: ['rubber', '#3a2a26'], steel: ['steel', '#8e9096'], dark: DARK, accent: BRASS }, focus: { x: 26, y: 68, h: 74 }, art: { w: 400, x: 20, y: 40 } },
  { id: 'karambit', length: 274, name: 'Karambit', slot: 'Melee', use: 'Knife', role: 'Top sprint speed between rooms, and the best thing to show off.',
    feel: 'Spins on the finger ring when drawn and inspected. Swinging never slows you down.',
    keep: 'Claw blade, finger grooves, finger ring.', change: 'Thick toy-like blade, brass guard and rivets, big readable ring.',
    stock: { body: ['steel', '#c9ccd2'], furniture: ['polymer', '#2f2b30'], magazine: STEEL, grip: ['leather', '#8a4b2a'], steel: ['steel', '#8e9096'], dark: DARK, accent: BRASS }, focus: { x: 50, y: 61, h: 48 }, art: { w: 330, x: 40, y: 70 } },
  { id: 'mallet', length: 180, name: 'Workshop mallet', slot: 'Melee', use: 'Inspection tool', role: 'Same speed as the knife. Tap a suspicious barrel and listen.',
    feel: 'A heavy twirl on the draw and a hollow knock on wood.',
    keep: 'Not a real weapon. It is a joiner\'s mallet from the clockwork workshop.', change: 'Oak head like a small barrel, brass bands, leather-wrapped handle.',
    stock: { body: ['paint', '#c5352b'], furniture: ['wood', '#b5713a'], magazine: STEEL, grip: ['leather', '#7a4024'], steel: STEEL, dark: DARK, accent: BRASS }, focus: { x: 0, y: 118, h: 80 }, art: { w: 330, x: 0, y: 150 }, whole: true },
];

const BLACK = ['polymer', '#2b2830'], WALNUT = ['wood', '#6b3a1f'], CHROME = ['steel', '#d4d6db'];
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
  { id: 'sundown', on: 'm4a1-s', name: 'Sundown Fade', family: 'candy', colors: ['#ffb21f', '#ff4a3a', '#c4249a', '#4a2fd0'], ...metal, note: 'Gold at the back, violet at the muzzle.' },
  { id: 'nautilus', on: 'mp5', name: 'Nautilus', family: 'pearl', colors: ['#d62fa0', '#7b3ff0', '#12b5d8', '#5ff0e0'], cover: ['body', 'furniture', 'magazine'], zones: { steel: CHROME, grip: BLACK }, note: 'Magenta to cyan.' },
  { id: 'scarab', on: 'ak-47', name: 'Scarab', family: 'pearl', colors: ['#f0a51c', '#a8b81c', '#0f9d58', '#0a6a78'], cover: ['body', 'furniture', 'magazine'], zones: { steel: CHROME, grip: BLACK }, note: 'Gold to emerald, like a beetle shell.' },
  { id: 'opal', on: 'm4a1-s', name: 'Sea Opal', family: 'pearl', colors: ['#f4e9e4', '#f2b3c8', '#9fd4ee', '#b6f0d0'], cover: ['body', 'furniture', 'magazine'], zones: { steel: ['brass', '#e2a93b'], grip: ['leather', '#8a4b2a'] }, note: 'Milky white with a pastel glow.' },
  { id: 'quench', on: 'karambit', name: 'Quench Blue', family: 'patina', variant: 0, seeded: true, cover: ['body', 'magazine'], zones: { steel: STEEL, accent: BRASS }, note: 'Case-hardened steel. Blue, violet, bronze and straw.' },
  { id: 'harbor', on: 'desert-eagle', name: 'Harbor Copper', family: 'patina', variant: 1, seeded: true, cover: ['body', 'magazine'], zones: { steel: ['steel', '#8e9096'], accent: ['brass', '#d0703f'] }, note: 'Hammered copper gone green in the sea air.' },
  { id: 'ripple', on: 'karambit', name: 'Ripple Steel', family: 'patina', variant: 2, seeded: true, cover: ['body', 'magazine'], zones: { steel: ['steel', '#6d6f78'], accent: BRASS }, note: 'Folded steel, etched so the layers show.' },
  { id: 'maestro', on: 'remington-870', name: 'Maestro', family: 'engraved', art: 'scroll', artScale: .5, colors: ['#c9ccd2', '#e8ab35'], cover: ['body', 'magazine'], zones: { furniture: WALNUT, grip: WALNUT, steel: CHROME, accent: ['brass', '#f0b83f'] }, note: 'Bright steel, gold scrollwork, walnut.' },
  { id: 'nightwatch', on: 'ak-47', name: 'Night Watch', family: 'engraved', art: 'scroll', artScale: .5, colors: ['#5b6a92', '#f0b03a'], cover: ['body', 'magazine'], zones: { furniture: ['wood', '#4a2718'], grip: ['wood', '#4a2718'], steel: ['steel', '#5b5f70'], accent: ['brass', '#f0b83f'] }, note: 'Blue-black steel with gold inlay.' },
  { id: 'shard', on: 'm4a1-s', name: 'Shard', family: 'hydro', art: 'shard', artScale: .8, ...paint, note: 'Angular splits in harbour colours.' },
  { id: 'halftone', on: 'mp5', name: 'Halftone Dusk', family: 'hydro', art: 'halftone', artScale: .75, ...paint, note: 'Comic-book dots over a sunset.' },
  { id: 'alleytag', on: 'm4a1-s', name: 'Alley Tag', family: 'hydro', art: 'alleytag', focus: { u: .722, v: .63, w: 6.4 }, flipText: true, ...paint, note: 'Taunts sprayed on a plaster wall.' },
];

export const WEAR = [
  { id: 'new', name: 'Factory New', at: .02, range: '0.00 to 0.07', text: 'Mirror-clean gloss, full colour, spotless gold.' },
  { id: 'minimal', name: 'Minimal Wear', at: .12, range: '0.07 to 0.15', text: 'Hairline scratches on sharp edges, a faint shine where hands go.' },
  { id: 'field', name: 'Field-Tested', at: .34, range: '0.15 to 0.45', text: 'Paint chipped off the corners down to brushed steel, first warm tarnish.' },
  { id: 'scarred', name: 'Battle-Scarred', at: .86, range: '0.45 to 1.00', text: 'Edges worn wide open, sun-faded colour, soot at the muzzle, dirt in the creases.' },
];
