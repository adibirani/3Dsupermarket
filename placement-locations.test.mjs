import test from 'node:test';
import assert from 'node:assert/strict';
import { groupProductLocations } from './placement-locations.js';

test('groups facings by product, shelf, row and slot', () => {
  const locations = groupProductLocations([
    { id: 'a', product_id: 'p', shelf_id: 'SHELF-2', label_group: 'label-1-2--1-4', side: -1 },
    { id: 'b', product_id: 'p', shelf_id: 'SHELF-2', label_group: 'label-1-2--1-4', side: -1 },
    { id: 'c', product_id: 'q', shelf_id: 'SHELF-2', label_group: 'label-1-2--1-4', side: -1 },
    { id: 'd', product_id: 'p', shelf_id: 'custom', label_group: 'custom', side: 1 }
  ]);
  const known = locations.get('p').find(location => location.shelf === 'SHELF-2');
  assert.equal(known.row, 3);
  assert.equal(known.slot, 5);
  assert.equal(known.placements.length, 2);
  assert.equal(locations.get('q')[0].placements.length, 1);
  assert.equal(locations.get('p').find(location => location.shelf === 'custom').row, null);
});
