import fs from 'fs';

// The game names a finish after what players read: Kraken's Toll is krakens-toll.
export const dashed = name => name.toLowerCase().replace(/['’]/g, '').replace(/ /g, '-');

// Every skin in the game: which look is on which weapon.
export const skins = JSON.parse(fs.readFileSync(new URL('../../../content/rewards/skins.json', import.meta.url))).skins;
