import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { EYE_HEIGHT, START, BANKS, moveWithCollisions } from './navigation.js';
import { installShop } from './shop.js';
import { api } from './api.js';
import { formatMoney } from './money.js';

let boot;
try { boot = await api.bootstrap(); }
catch (error) {
  document.getElementById('status').hidden = false;
  document.getElementById('status').textContent = error.message;
  document.getElementById('enter').disabled = true;
  throw error;
}
const catalog = boot.products.map(p => ({...p, price:p.sale_price_minor, original:p.discount_percent ? p.base_price_minor : null, discount:p.discount_percent, thumbnail:null}));
const productById = new Map(catalog.map(p => [p.id,p]));
const placements = boot.placements;
const placementByPosition = new Map(placements.map(p => [[p.position_x,p.position_y,p.position_z,p.side,p.kind,p.visual_variant].map(v=>Number(v).toFixed(3)).join('|'),p]));
const productByLabel = new Map();
const labelByVariant = new Map();
for (const placement of placements) {
  const p=productById.get(placement.product_id);
  productByLabel.set(placement.label_group,p);
  if(!p.demo)continue;
  if (![1,2,4].includes(placement.kind)) labelByVariant.set(placement.visual_variant,p.name);
  else if (!labelByVariant.has(placement.visual_variant)) labelByVariant.set(placement.visual_variant,p.name);
}
const formatMinor = formatMoney;

const $=id=>document.getElementById(id);
const scene=new THREE.Scene();
scene.background=new THREE.Color('#dce5df');
scene.fog=new THREE.Fog('#dce5df',19,40);
const camera=new THREE.PerspectiveCamera(62,innerWidth/innerHeight,.08,55);
camera.rotation.order='YXZ';
let renderer;
try {
  renderer=new THREE.WebGLRenderer({antialias:true,powerPreference:'high-performance',preserveDrawingBuffer:true});
} catch {
  $('status').textContent='WebGL در دسترس نیست؛ شتاب گرافیکی مرورگر را فعال کنید.';
  $('enter').disabled=true;
  throw new Error('WebGL unavailable');
}
renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));
renderer.setSize(innerWidth,innerHeight);
renderer.outputColorSpace=THREE.SRGBColorSpace;
renderer.toneMapping=THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure=1.25;
$('viewport').appendChild(renderer.domElement);
scene.add(new THREE.HemisphereLight('#fff8e9','#8e9c88',2.5));
const sun=new THREE.DirectionalLight('#fff5df',2.2);
sun.position.set(-3,9,5);scene.add(sun);

const geometries={box:new THREE.BoxGeometry(1,1,1),package:new RoundedBoxGeometry(1,1,1,3,.065),cyl:new THREE.CylinderGeometry(1,1,1,20),cone:new THREE.CylinderGeometry(.48,1,1,20),plane:new THREE.PlaneGeometry(1,1),shadow:new THREE.PlaneGeometry(1,1)};
geometries.shadow.rotateX(-Math.PI/2);
const batches=new Map(), materials=new Map();
  let currentProduct=null;
function material(color){
  if(!materials.has(color)) materials.set(color,new THREE.MeshLambertMaterial({color}));
  return materials.get(color);
}
const matrix=new THREE.Matrix4(),quat=new THREE.Quaternion(),axis=new THREE.Vector3(0,1,0);
function part(type,color,x,y,z,sx,sy,sz,ry=0,custom){
  const mat=custom||material(color),key=type+'_'+mat.uuid;
  if(!batches.has(key)) batches.set(key,{geo:geometries[type],mat,items:[],ids:[]});
  quat.setFromAxisAngle(axis,ry);
  matrix.compose(new THREE.Vector3(x,y,z),quat,new THREE.Vector3(sx,sy,sz));
  batches.get(key).items.push(matrix.clone());
  batches.get(key).ids.push(currentProduct);
}
function box(color,x,y,z,sx,sy,sz){part('box',color,x,y,z,sx,sy,sz);}
function packageBox(color,x,y,z,sx,sy,sz){part('package',color,x,y,z,sx,sy,sz);}
function floorMaterial(){
  const canvas=document.createElement('canvas');canvas.width=canvas.height=128;const ctx=canvas.getContext('2d');
  ctx.fillStyle='#d8d1c0';ctx.fillRect(0,0,128,128);
  for(let i=0;i<650;i++){const x=(i*47)%128,y=(i*83)%128;ctx.fillStyle=i%2?'#ffffff12':'#655c4a10';ctx.fillRect(x,y,1+(i%3),1+(i%2));}
  ctx.strokeStyle='#b7b09f';ctx.lineWidth=2;ctx.strokeRect(1,1,126,126);
  const tex=new THREE.CanvasTexture(canvas);tex.colorSpace=THREE.SRGBColorSpace;tex.wrapS=tex.wrapT=THREE.RepeatWrapping;tex.repeat.set(10,22);tex.anisotropy=Math.min(2,renderer.capabilities.getMaxAnisotropy());
  return new THREE.MeshLambertMaterial({map:tex});
}
function contactShadowMaterial(){
  const canvas=document.createElement('canvas');canvas.width=canvas.height=64;const ctx=canvas.getContext('2d');
  const gradient=ctx.createRadialGradient(32,32,2,32,32,32);gradient.addColorStop(0,'#30281f88');gradient.addColorStop(.45,'#30281f45');gradient.addColorStop(1,'#30281f00');
  ctx.fillStyle=gradient;ctx.fillRect(0,0,64,64);
  const texture=new THREE.CanvasTexture(canvas);
  return new THREE.MeshBasicMaterial({map:texture,transparent:true,opacity:.55,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1});
}
const contactShadow=contactShadowMaterial();
function surfaceText(lines,{bg='#f9f7ec',fg='#264b39',width=512,height=128}={}){
  const canvas=document.createElement('canvas');canvas.width=width;canvas.height=height;
  const ctx=canvas.getContext('2d');ctx.fillStyle=bg;ctx.fillRect(0,0,width,height);
    for(const l of lines){ctx.fillStyle=l.color||fg;ctx.font=`${l.bold?'bold ':''}${(l.size||40)+4}px Arial`;ctx.textAlign=l.align||'center';ctx.textBaseline='middle';ctx.fillText(l.text,l.x??width/2,l.y??height/2);if(l.strike){const w=ctx.measureText(l.text).width;ctx.fillRect((l.x??width/2)-w/2,(l.y??height/2),w,2);}}
  const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;texture.anisotropy=Math.min(4,renderer.capabilities.getMaxAnisotropy());
  return new THREE.MeshBasicMaterial({map:texture});
}
function sign(text,x,y,z,w,h,rotation=0,bg='#234d3b',fg='#f5eedc'){
  const mat=surfaceText([{text,size:Math.min(48,Math.floor(760/text.length)),bold:true}],{bg,fg});
  part('plane',null,x,y,z,w,h,1,rotation,mat);
}

// A ten-metre-wide shop, two full aisles and generous cross aisles.
part('box',null,0,-.09,1,10.4,.18,22,0,floorMaterial());
box('#f0ede1',0,-.015,-.45,10.2,.025,17.1);
const points=[];
for(let x=-5;x<=5;x+=1){points.push(x,.003,-9,x,.003,8);}
for(let z=-9;z<=8;z+=1){points.push(-5.1,.003,z,5.1,.003,z);}
const grid=new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position',new THREE.Float32BufferAttribute(points,3)),new THREE.LineBasicMaterial({color:'#d7d7c9'}));scene.add(grid);
box('#e8e9de',-5.2,1.8,-.5,.2,3.6,17.4);
box('#e8e9de',5.2,1.8,-.5,.2,3.6,17.4);
box('#e8e9de',0,1.8,-9.1,10.4,3.6,.2);
box('#2e5844',0,1.6,-8.97,10.2,2.1,.06);
box('#d6c1a0',0,.25,-8.92,10.2,.5,.1);
sign('مواد غذایی روزمره',0,2.03,-8.92,4.6,.5);
for(const x of [-4.5,-3,-1.5,0,1.5,3,4.5])box('#52745b',x,1.45,-8.92,.025,1.55,.06);
// Solid roof, visible simple strip fittings; no dynamic shadows or reflections.
box('#f7f5e9',0,3.62,-.5,10.5,.16,17.5);
for(const x of [-1.8,1.8])for(const z of [-6,-1,4]){
  box('#cbcfc2',x,3.47,z,.38,.1,2.3);
  box('#ffffe9',x,3.407,z,.27,.025,2.13);
}
for(const x of [-5.08,5.08]){box('#41634c',x,2.98,-.5,.08,.22,17);box('#c3b293',x,.12,-.5,.07,.24,17);}

// Entrance opening remains empty. Glazing and framing agree with collision geometry.
const glass=new THREE.MeshBasicMaterial({color:'#b3d3c9',transparent:true,opacity:.19,depthWrite:false,side:THREE.DoubleSide});
for(const [a,b] of [[-5.1,-3.2],[-.4,5.1]]){
  const cx=(a+b)/2;
  box('#f0f0e5',cx,.38,8.1,b-a,.76,.16);
  part('box',null,cx,1.93,8.1,b-a,2.33,.045,0,glass);
  box('#41634c',cx,3.13,8.1,b-a,.12,.16);
  for(let x=a;x<=b+.01;x+=Math.min(1.83,b-a))box('#41634c',x,1.86,8.1,.055,2.55,.12);
}
for(const x of [-3.2,-.4])box('#234d3b',x,1.68,8.1,.12,3.36,.18);
box('#234d3b',-1.8,3.14,8.1,2.92,.46,.22);
sign('بازارچه',-1.8,3.14,8.225,2.3,.31);
sign('۰۱   /   مواد غذایی',-1.8,2.68,7.98,1.75,.22,Math.PI,'#f5eedc','#234d3b');
box('#51715b',-1.8,.009,8.8,2.3,.018,1.25);
for(let i=0;i<12;i++)box('#6f8b72',-2.83+i*.187,.02,8.8,.014,.005,1.15);

const priceMats=new Map();
for(const product of catalog){
  const discount=product.discount>0;
  const lines=discount?[
    {text:product.discount.toLocaleString('fa-IR')+'٪ تخفیف',size:24,bold:true,x:390,y:20,color:'#b44931'},
    {text:formatMinor(product.price,product.currency),size:38,bold:true,x:256,y:62},
    {text:formatMinor(product.original,product.currency),size:23,x:256,y:105,color:'#77796a',strike:true}
  ]:[{text:formatMinor(product.price,product.currency),size:48,bold:true,x:200,y:65},{text:'هر عدد',size:26,x:425,y:68,color:'#73816e'}];
  priceMats.set(product.id,surfaceText(lines,{bg:discount?'#fff0c7':'#fffdf3'}));
}
const productMats=Array.from({length:8},(_,i)=>{
  const canvas=document.createElement('canvas');canvas.width=256;canvas.height=128;const ctx=canvas.getContext('2d');
  const palette=[['#ffe3a0','#bf6d12'],['#d9efbd','#287447'],['#ffe0be','#b63829'],['#ffd1a4','#743f2a'],['#c6f0e8','#087c82'],['#ffe1a8','#b86512'],['#ebe3ad','#62722a'],['#d3f0cb','#21814d']][i];
  const wash=ctx.createLinearGradient(0,0,256,128);wash.addColorStop(0,palette[0]);wash.addColorStop(1,'#fffaf0');ctx.fillStyle=wash;ctx.fillRect(0,0,256,128);
  ctx.fillStyle=palette[1];ctx.fillRect(0,0,256,20);ctx.fillStyle='#ffffff';ctx.font='bold 16px Arial';ctx.textAlign='right';ctx.fillText('هرروز  /  منتخب بازارچه',245,14);
  ctx.fillStyle='#ffffffa8';ctx.beginPath();ctx.arc(211,72,43,0,Math.PI*2);ctx.fill();ctx.strokeStyle=palette[1];ctx.lineWidth=3;ctx.stroke();
  ctx.save();ctx.translate(211,72);ctx.fillStyle=palette[1];ctx.strokeStyle=palette[1];ctx.lineWidth=3;
  const oval=(x,y,rx,ry,angle=0)=>{ctx.beginPath();ctx.ellipse(x,y,rx,ry,angle,0,Math.PI*2);ctx.fill();};
  if(i===0||i===5){ctx.fillStyle='#f8f0df';ctx.beginPath();ctx.ellipse(0,12,31,14,0,0,Math.PI*2);ctx.fill();ctx.fillStyle='#c68b45';for(let n=0;n<7;n++)oval(-22+n*7,8+(n%2)*6,3,5,-.4);}
  else if(i===1){for(let n=0;n<4;n++){ctx.beginPath();ctx.moveTo(-24+n*4,-19+n*7);ctx.bezierCurveTo(12,-12+n*5,18,7+n*3,-18,20-n*3);ctx.stroke();}}
  else if(i===2||i===6){for(let n=0;n<18;n++){ctx.save();ctx.translate(((n*17)%48)-24,((n*23)%42)-21);ctx.rotate(n*.6);oval(0,0,2,6);ctx.restore();}}
  else if(i===3||i===4){for(let n=0;n<6;n++){ctx.save();ctx.translate(((n*19)%40)-20,((n*13)%34)-17);ctx.rotate(n*.9);oval(0,0,6,10);ctx.restore();}if(i===4){ctx.strokeStyle='#f8f0df';ctx.beginPath();ctx.moveTo(-24,20);ctx.quadraticCurveTo(0,-29,25,18);ctx.stroke();}}
  else {ctx.fillStyle='#f8f0df';ctx.beginPath();ctx.moveTo(-25,15);ctx.quadraticCurveTo(-29,-8,0,-19);ctx.quadraticCurveTo(29,-8,25,15);ctx.closePath();ctx.fill();}
  ctx.restore();
  ctx.fillStyle='#263a30';ctx.font='bold 37px Arial';ctx.textAlign='right';ctx.fillText(labelByVariant.get(i),135,59,126);
  ctx.fillStyle=palette[1];ctx.fillRect(9,72,125,4);ctx.fillStyle='#59665a';ctx.font='bold 14px Arial';ctx.fillText('مواد غذایی باکیفیت',134,91);
  ctx.fillStyle='#ffffff';ctx.fillRect(9,101,120,18);ctx.fillStyle=palette[1];ctx.font='bold 14px Arial';ctx.fillText(['غلات کامل','سبک ایتالیایی','بسته خانوادگی','عطر دلپذیر','ترکیب تازه','ترد و خوشمزه','طبیعی','تازه مزرعه'][i],124,114);
  const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;texture.anisotropy=Math.min(2,renderer.capabilities.getMaxAnisotropy());
  return new THREE.MeshBasicMaterial({map:texture});
});
const colors=['#d99524','#4c9a55','#d84e37','#eba62e','#2f9292','#a76643','#a7a04b','#5d9b5e'];
const customPackageMaterials=new Map();
function packageMaterial(product,variant){
  if(product.demo)return productMats[variant];
  if(customPackageMaterials.has(product.id))return customPackageMaterials.get(product.id);
  const canvas=document.createElement('canvas');canvas.width=256;canvas.height=128;
  const ctx=canvas.getContext('2d');ctx.drawImage(productMats[variant].map.image,0,0);
  ctx.fillStyle='#fff3d8';ctx.fillRect(6,23,132,96);
  ctx.fillStyle='#263a30';ctx.font='bold 34px Arial';ctx.textAlign='right';
  ctx.fillText(product.name,134,60,126);
  ctx.fillStyle='#59665a';ctx.font='bold 15px Arial';ctx.fillText(product.brand,134,88,126);
  const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;
  const material=new THREE.MeshBasicMaterial({map:texture});
  customPackageMaterials.set(product.id,material);return material;
}
let products=0,tags=0;
function product(kind,color,x,base,z,side,variant){
  const ry=side*Math.PI/2;
  const labelIndex=kind===2?7:kind===1?6:kind===4?5:variant;
  const placement=placementByPosition.get([x,base+.19,z,side,kind,variant].map(v=>Number(v).toFixed(3)).join('|'));
  if(!placement) throw new Error(`Missing backend placement at ${x},${base},${z}`);
  const placedProduct=productById.get(placement.product_id);
  if(!placedProduct.demo)kind=0;
  currentProduct=placement.id;
  part('shadow',null,x,base-.024,z,.34,.27,1,0,contactShadow);
  if(kind===0){
    packageBox(color,x,base+.19,z,.23,.38,.24);
    part('plane',null,x+side*.116,base+.19,z,.205,.25,1,ry,packageMaterial(placedProduct,variant));
    box('#ece4cc',x,base+.385,z,.22,.009,.22);
  } else if(kind===1){
    part('cyl',color,x,base+.135,z,.102,.27,.102);
    part('cyl','#c8cec0',x,base+.275,z,.104,.01,.104);
    part('cyl','#f1e5bf',x,base+.14,z,.103,.13,.103);
    part('plane',null,x+side*.104,base+.14,z,.13,.1,1,ry,productMats[labelIndex]);
  } else if(kind===2){
    part('cyl',color,x,base+.14,z,.086,.28,.086);
    part('cone',color,x,base+.305,z,.086,.05,.086);
    part('cyl',color,x,base+.36,z,.041,.06,.041);
    part('cyl','#e8e6d5',x,base+.399,z,.047,.018,.047);
    part('cyl','#f1e6c9',x,base+.15,z,.088,.12,.088);
    part('plane',null,x+side*.09,base+.15,z,.13,.09,1,ry,productMats[labelIndex]);
  } else if(kind===3){
    part('cyl',color,x,base+.12,z,.11,.24,.11);
    part('cyl','#385742',x,base+.254,z,.115,.028,.115);
    part('cyl','#f0dfb7',x,base+.12,z,.112,.12,.112);
  } else {
    packageBox(color,x,base+.145,z,.20,.29,.22);
    part('plane',null,x+side*.102,base+.145,z,.18,.19,1,ry,productMats[labelIndex]);
  }
  products++;
  currentProduct=null;
}
const heights=[.28,.76,1.24,1.72];
BANKS.forEach((x,bank)=>{
  box('#405449',x,.12,-1,.94,.24,9);
  box('#d5c9ad',x,1.13,-1,.065,2.02,9);
  for(const z of [-5.45,-2.5,.5,3.45]){
    for(const side of [-1,1])box('#6b796b',x+side*.42,1.12,z,.045,2.15,.055);
  }
  heights.forEach((h,level)=>{
    box('#e9e5d6',x,h,-1,.94,.06,9);
    for(const side of [-1,1]){
          box('#27332f',x+side*.475,h-.018,-1,.035,.14,9);
      for(let slot=0;slot<9;slot++){
        const z=-5+slot;
        const variant=(bank*3+level+slot)%8;
        const labelProduct=productByLabel.get(`label-${bank}-${level}-${side}-${slot}`);
          const labelWidth=[.90,.85,.80,.74][level];
          const labelHeight=[.23,.19,.16,.135][level];
          if(labelProduct)part('plane',null,x+side*.494,h-.015,z,labelWidth,labelHeight,1,side*Math.PI/2,priceMats.get(labelProduct.id));tags++;
        for(let facing=0;facing<3;facing++){
          product((bank*2+level+Math.floor(slot/3))%5,colors[variant],x+side*.29,h+.03,z+(facing-1)*.285,side,variant);
        }
      }
    }
  });
  // Flat end cheeks give a tidy, inexpensive shop-fitting silhouette.
  for(const z of [-5.51,3.51]){
    box('#d5c4a4',x,1.075,z,.99,1.91,.07);
    box('#234d3b',x,1.76,z+Math.sign(z+1)*.04,.9,.34,.02);
  }
  sign(['مواد غذایی','روزانه','نوشیدنی'][bank],x,1.76,3.572,.83,.23);
  for(const side of [-1,1]){
    box('#234d3b',x+side*.45,2.22,-1,.055,.27,9);
    sign(['غلات و حبوبات','کالاهای روزانه','نوشیدنی‌ها'][bank],x+side*.481,2.22,.7,2.4,.21,side*Math.PI/2);
  }
});
// A small back-wall counter, outside both clear walking routes.
box('#d2bea0',0,.43,-8.55,4.3,.86,.66);
box('#f1e9d5',0,.89,-8.55,4.4,.06,.74);
for(const x of [-1.45,0,1.45]){box('#bcc7aa',x,1.1,-8.52,1.14,.35,.45);for(let i=0;i<5;i++)part('cyl','#789259',x-.42+i*.2,1.32,-8.52,.09,.15,.09);}

// All repeated geometry is submitted in instanced batches, including shelf labels.
const productMeshes=[];
for(const {geo,mat,items,ids} of batches.values()){
  const mesh=new THREE.InstancedMesh(geo,mat,items.length);
  items.forEach((m,i)=>mesh.setMatrixAt(i,m));
  mesh.instanceMatrix.needsUpdate=true;mesh.computeBoundingSphere();scene.add(mesh);
  mesh.userData.placementIds=ids;if(ids.some(id=>id!==null))productMeshes.push(mesh);
}
const shop=installShop({THREE,scene,camera,renderer,catalog,productMeshes,placements,api,initialCart:boot.cart});
let position={x:1.8,z:4.6},yaw=0,pitch=-.015,active=false,dragging=false;
const keys=new Set();let vx=0,vz=0,last=performance.now();
  let crouched=false,eyeHeight=EYE_HEIGHT;
  function setCrouch(value){
    crouched=value;
    $('crouch').textContent=value?'ایستادن':'نشستن';
    $('crouch').setAttribute('aria-pressed',String(value));
    if(value)pitch=Math.min(pitch,-.3);
  }
  $('crouch').onclick=()=>{setCrouch(!crouched);$('viewport').focus();};
function reset(){position={...START};yaw=0;pitch=-.015;vx=0;vz=0;keys.clear();}
function start(){position={x:1.8,z:4.6};yaw=0;pitch=-.015;vx=0;vz=0;keys.clear();active=true;$('welcome').hidden=true;$('controls').hidden=false;$('touch').hidden=!matchMedia('(pointer:coarse)').matches;$('viewport').focus();}
$('enter').onclick=start;
$('reset').onclick=reset;
$('help-toggle').onclick=()=>{const opened=$('help').hidden;$('help').hidden=!opened;$('help-toggle').setAttribute('aria-expanded',String(opened));};
$('mouse').onclick=()=>{
  const request=renderer.domElement.requestPointerLock;
  if(request){const result=request.call(renderer.domElement);result?.catch?.(()=>{$('status').hidden=false;$('status').textContent='برای نگاه، روی تصویر کلیک کنید و بکشید.';});}
};
document.addEventListener('pointerlockchange',()=>{$('mouse').classList.toggle('locked',document.pointerLockElement===renderer.domElement);});
const movementCodes=['KeyW','KeyA','KeyS','KeyD','ArrowUp','ArrowDown','ArrowLeft','ArrowRight','KeyQ','KeyE'];
addEventListener('keydown',e=>{
  if(!active||['INPUT','SELECT','BUTTON','TEXTAREA'].includes(document.activeElement?.tagName))return;
    if(e.code==='KeyC'&&!e.repeat){e.preventDefault();setCrouch(!crouched);return;}
  if(movementCodes.includes(e.code)){e.preventDefault();keys.add(e.code);}
});
addEventListener('keyup',e=>keys.delete(e.code));
addEventListener('blur',()=>{keys.clear();dragging=false;vx=vz=0;});
document.addEventListener('visibilitychange',()=>{keys.clear();vx=vz=0;last=performance.now();});
let pointerStart;
  renderer.domElement.addEventListener('pointerdown',e=>{if(!active)return;pointerStart={x:e.clientX,y:e.clientY};dragging=true;$('status').hidden=true;if(document.pointerLockElement!==renderer.domElement)renderer.domElement.setPointerCapture(e.pointerId);});
  renderer.domElement.addEventListener('pointerup',e=>{
    if(document.pointerLockElement===renderer.domElement){
      const rect=renderer.domElement.getBoundingClientRect();shop.pick(rect.left+rect.width/2,rect.top+rect.height/2);
    }else if(pointerStart&&Math.hypot(e.clientX-pointerStart.x,e.clientY-pointerStart.y)<5)shop.pick(e.clientX,e.clientY);
    pointerStart=null;
  });
renderer.domElement.addEventListener('pointermove',e=>{
  if(!active||(!dragging&&document.pointerLockElement!==renderer.domElement))return;
  yaw-=e.movementX*.0025;pitch=THREE.MathUtils.clamp(pitch-e.movementY*.002,-.48,.42);
});
for(const event of ['pointerup','pointercancel','lostpointercapture'])renderer.domElement.addEventListener(event,()=>dragging=false);
const touchCodes={forward:'KeyW',back:'KeyS',left:'KeyA',right:'KeyD'};
for(const b of document.querySelectorAll('[data-move]')){
  b.onpointerdown=e=>{e.preventDefault();b.setPointerCapture(e.pointerId);keys.add(touchCodes[b.dataset.move]);};
  for(const event of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(event,()=>keys.delete(touchCodes[b.dataset.move]));
}
$('quality').onchange=()=>{renderer.setPixelRatio($('quality').value==='low'?1:Math.min(devicePixelRatio,1.5));resizeScene();};
function resizeScene(){const {width,height}=$('viewport').getBoundingClientRect();camera.aspect=width/height;camera.updateProjectionMatrix();renderer.setSize(width,height);}
new ResizeObserver(resizeScene).observe($('viewport'));
function update(now){
  if(window.promoManual)return;
  const dt=Math.min((now-last)/1000,.05);last=now;
  if(active){
    let f=Number(keys.has('KeyW')||keys.has('ArrowUp'))-Number(keys.has('KeyS')||keys.has('ArrowDown'));
    let s=Number(keys.has('KeyD')||keys.has('ArrowRight'))-Number(keys.has('KeyA')||keys.has('ArrowLeft'));
    const length=Math.hypot(f,s);if(length){f/=length;s/=length;}
    yaw+=(Number(keys.has('KeyQ'))-Number(keys.has('KeyE')))*dt*1.1;
    const tx=(-Math.sin(yaw)*f+Math.cos(yaw)*s)*1.8;
    const tz=(-Math.cos(yaw)*f-Math.sin(yaw)*s)*1.8;
    const blend=1-Math.exp(-dt*12);vx+=(tx-vx)*blend;vz+=(tz-vz)*blend;
    position=moveWithCollisions(position,vx*dt,vz*dt);
    $('location').textContent=position.z>7.9?'ورودی فروشگاه':position.z>3.8?'فضای ورودی':position.z< -5.9?'انتهای فروشگاه':position.x<0?'راهرو اول · مواد غذایی':'راهرو دوم · محصولات روزانه';
  }
    const targetHeight=crouched ? .78 : EYE_HEIGHT;
    eyeHeight+=(targetHeight-eyeHeight)*(1-Math.exp(-dt*12));
    camera.position.set(position.x,eyeHeight,position.z);camera.rotation.set(pitch,yaw,0,'YXZ');
    shop.updateGuide();
  renderer.render(scene,camera);
  requestAnimationFrame(update);
}
$('status').hidden=true;
window.supermarket={
  catalog,shop,camera,renderer,scene,start,
  pose:(x,z,y,p)=>{position=moveWithCollisions(position,x-position.x,z-position.z);yaw=y;pitch=p;camera.position.set(position.x,EYE_HEIGHT,position.z);camera.rotation.set(pitch,yaw,0,'YXZ');resizeScene();renderer.render(scene,camera);},
  getState:()=>({position:{...position},yaw,pitch,eyeHeight:EYE_HEIGHT,active,products,tags,drawCalls:renderer.info.render.calls,triangles:renderer.info.render.triangles,geometries:renderer.info.memory.geometries,textures:renderer.info.memory.textures}),
  reset,
  // Deterministic navigation aid for local verification, with collision applied.
  move:(dx,dz)=>{position=moveWithCollisions(position,dx,dz);return {...position};},
};
requestAnimationFrame(update);
