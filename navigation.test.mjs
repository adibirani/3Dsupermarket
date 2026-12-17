import { test } from 'node:test';
import assert from 'node:assert/strict';
import { START, isWalkable, moveWithCollisions } from './navigation.js';
test('walk from exterior through entrance and the entire first aisle',()=>{
  for(let z=START.z;z>=-7.4;z-=.05) assert.ok(isWalkable(-1.8,z),`blocked at ${z}`);
});
test('both cross aisles connect both shopping aisles',()=>{
  for(const z of [5.3,-7.3]) for(let x=-1.8;x<=1.8;x+=.05) assert.ok(isWalkable(x,z));
  for(let z=-7.3;z<=5.3;z+=.05) assert.ok(isWalkable(1.8,z));
});
test('shelves, walls and entrance glazing prevent passage even on a long move',()=>{
  assert.ok(!isWalkable(0,0));
  assert.ok(!isWalkable(1,8.1));
  assert.ok(!isWalkable(5.15,0));
  assert.ok(!isWalkable(0,-8.3));
  const p=moveWithCollisions({x:-1.8,z:0},4,0);
  assert.ok(p.x<-.7);
  const q=moveWithCollisions({x:1.8,z:7},0,4);
  assert.ok(q.z<7.8);
});
test('diagonal movement slides along shelf and preserves a walkable result',()=>{
  const p=moveWithCollisions({x:-1.8,z:2},3,-3);
  assert.ok(isWalkable(p.x,p.z));
  assert.ok(p.z<0);
});
