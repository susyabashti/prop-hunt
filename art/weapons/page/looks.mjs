// Prints every material, finish, glove and wear tier as JSON for the game: node page/looks.mjs
// Colours are sRGB hex, lengths are millimetres. export.py adds each weapon's size and saves the result.
import { FAMILIES, FINISHES, GLOVES, GLOVE_CUTS, GLOVE_ZONES, HUNTERS, SPARE, WEAPONS, WEAR, ZONES } from './data.js';

const zones = (stock = {}, all = Object.keys(stock)) => Object.fromEntries(all.filter(z => stock[z]).map(z => [z, { kind: stock[z][0], colour: stock[z][1] }]));
// The game names a finish after what players read: Kraken's Toll is krakens-toll.
const dashed = name => name.toLowerCase().replace(/['’]/g, '').replace(/ /g, '-');
const finish = f => ({
  id: f.cut ? f.id : dashed(f.name), name: f.name, family: f.family, about: f.note,
  ...(f.on && { shownOn: f.on }), ...(f.cut && { model: f.cut }), ...(f.set && { matches: dashed(FINISHES.find(x => x.id === f.set).name) }),
  covers: f.cover, zones: zones(f.zones),
  ...(f.variant !== undefined && { variant: f.variant }), ...(f.seeded && { hasPatternNumber: true }),
  ...(f.colors && { colours: f.colors }), ...(f.span && { fade: f.span }),
  ...(f.art && { art: { picture: f.art, ...(f.tile && { tiles: true }), ...(f.flipText && { readsBothWays: true }),
    ...(f.focus && { focus: f.focus }), ...(f.artScale && { scale: f.artScale }), ...(f.artMap && { place: f.artMap }) } }),
});
console.log(JSON.stringify({
  format: 1,
  weaponZones: ZONES, gloveZones: GLOVE_ZONES,
  weapons: WEAPONS.map(w => ({ id: w.id, name: w.name, zones: zones({ ...SPARE, ...w.stock }, ZONES), art: w.art, focus: w.focus, ...(w.whole && { paintsFurniture: true }), ...(w.slot !== 'Melee' && { hasMuzzle: true }) })),
  finishes: FINISHES.map(finish),
  families: FAMILIES.map(f => ({ id: f.id, name: f.name })),
  gloves: GLOVE_CUTS.map(g => ({ id: g.id, name: g.name, zones: zones(g.stock) })),
  gloveSkins: GLOVES.map(finish),
  hunters: HUNTERS.map(h => ({ id: h.id, breadth: h.breadth, gloves: { name: h.own.name, model: h.own.model, zones: zones(h.own.stock) }, zones: zones({ skin: h.skin, nail: h.nail }) })),
  wear: WEAR.map(w => ({ id: w.id, name: w.name, shownAt: w.at })),
}, null, 1));
