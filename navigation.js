export const EYE_HEIGHT = 1.65;
export const RADIUS = 0.24;
export const START = { x: -1.8, z: 10.4, yaw: 0 };
export const BANKS = [-3.65, 0, 3.65];
export const SHELF_MIN_Z = -5.5;
export const SHELF_MAX_Z = 3.5;
export const obstacles = [
  { minX:-2.2,maxX:2.2,minZ:-8.92,maxZ:-8.18,kind:'counter' },
  ...BANKS.map(x => ({ minX:x-.49, maxX:x+.49, minZ:SHELF_MIN_Z, maxZ:SHELF_MAX_Z, kind:'shelf' })),
  { minX:-5.3,maxX:-5.1,minZ:-9,maxZ:8.2,kind:'wall' },
  { minX:5.1,maxX:5.3,minZ:-9,maxZ:8.2,kind:'wall' },
  { minX:-5.3,maxX:5.3,minZ:-9.2,maxZ:-9,kind:'wall' },
  { minX:-5.3,maxX:-3.2,minZ:8,maxZ:8.2,kind:'front' },
  { minX:-.4,maxX:5.3,minZ:8,maxZ:8.2,kind:'front' },
];
export function isWalkable(x,z) {
  if (x < -4.85 || x > 4.85 || z < -8.7 || z > 12) return false;
  return !obstacles.some(b => {
    const dx=x-Math.max(b.minX,Math.min(x,b.maxX));
    const dz=z-Math.max(b.minZ,Math.min(z,b.maxZ));
    return dx*dx+dz*dz < RADIUS*RADIUS;
  });
}
export function moveWithCollisions(position,dx,dz) {
  const n=Math.max(1,Math.ceil(Math.hypot(dx,dz)/.08));
  let {x,z}=position;
  for(let i=0;i<n;i++) {
    if(isWalkable(x+dx/n,z)) x+=dx/n;
    if(isWalkable(x,z+dz/n)) z+=dz/n;
  }
  return {x,z};
}
