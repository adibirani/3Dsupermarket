// Seeded label groups identify shelf banks, levels and slots. Other placements
// retain their recorded coordinates without assuming a layout.
export function groupProductLocations(placements) {
  const products = new Map();
  for (const placement of placements) {
    const groups = products.get(placement.product_id) || new Map();
    products.set(placement.product_id, groups);
    const match = /^label-(\d+)-(\d+)-(-?1)-(\d+)$/.exec(placement.label_group || '');
    const known = match && placement.shelf_id === 'SHELF-' + (Number(match[1]) + 1) &&
      Number(match[3]) === placement.side;
    const key = known ? placement.label_group : placement.id;
    if (!groups.has(key)) {
      groups.set(key, {
        shelf: placement.shelf_id,
        row: known ? Number(match[2]) + 1 : null,
        slot: known ? Number(match[4]) + 1 : null,
        side: placement.side,
        placements: []
      });
    }
    groups.get(key).placements.push(placement);
  }
  return new Map([...products].map(([id, groups]) => [id, [...groups.values()].sort((a, b) =>
    a.shelf.localeCompare(b.shelf, 'en', { numeric: true }) ||
    (a.row ?? 0) - (b.row ?? 0) || (a.slot ?? 0) - (b.slot ?? 0) || a.side - b.side
  )]));
}
