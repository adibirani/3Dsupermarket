import { formatMoney } from './money.js';
export function installShop({THREE,scene,camera,renderer,catalog,productMeshes,placements,api,initialCart}){
  let cartQueue=Promise.resolve();
  const rail=document.createElement('aside');rail.id='cart-rail';rail.dir='rtl';rail.innerHTML='<button id="cart-open" aria-label="باز کردن سبد خرید">🛒<b id="cart-count">۰</b></button><div class="rail-label">سبد شما</div><div id="cart-icons"></div><button id="cart-summary">۰ ریال</button>';document.body.append(rail);
  const panel=document.createElement('aside');panel.id='shop-panel';panel.dir='rtl';panel.hidden=true;document.body.append(panel);
  const toast=document.createElement('div');toast.id='shop-toast';toast.role='status';toast.hidden=true;document.body.append(toast);
  const cart=new Map();let selected=null,cartState=initialCart,timer;
  const byId=new Map(catalog.map(p=>[p.id,p])),placementById=new Map(placements.map(p=>[p.id,p]));
  const originals=new WeakMap();
  let shelfAvailability={};
  let groupAvailability=new Map(),trackedProducts=new Set();
  function placementHasStock(id){
    const place=placementById.get(id);
    if(!place||!trackedProducts.has(place.product_id))return true;
    return (groupAvailability.get(place.product_id+'|'+place.label_group)||0)>0;
  }
  for(const mesh of productMeshes){
    const matrices=[];
    mesh.userData.placementIds.forEach((id,i)=>{const matrix=new THREE.Matrix4();mesh.getMatrixAt(i,matrix);matrices.push(matrix);});
    originals.set(mesh,matrices);
  }
  function updateShelves(availability){
    if(!availability)return;
    shelfAvailability=availability;
    trackedProducts=new Set();
    groupAvailability=new Map();
    for(const [id,count] of Object.entries(availability)){
      const place=placementById.get(id);if(!place)continue;
      trackedProducts.add(place.product_id);
      const key=place.product_id+'|'+place.label_group;
      groupAvailability.set(key,(groupAvailability.get(key)||0)+count);
    }
    for(const mesh of productMeshes){
      let changed=false;
      mesh.userData.placementIds.forEach((id,i)=>{
        if(!id)return;
        const hidden=!placementHasStock(id);
        const matrix=originals.get(mesh)[i];
        mesh.setMatrixAt(i,hidden?matrix.clone().scale(new THREE.Vector3(0,0,0)):matrix);
        changed=true;
      });
      if(changed)mesh.instanceMatrix.needsUpdate=true;
    }
  }
  const money=formatMoney,fa=n=>n.toLocaleString('fa-IR');
  let guideTarget=null;
  const marker=new THREE.Mesh(new THREE.SphereGeometry(.09,12,8),new THREE.MeshBasicMaterial({color:0xffcc48}));
  marker.visible=false;marker.raycast=()=>{};scene.add(marker);
  const guideHud=document.createElement('div');guideHud.id='guide-hud';guideHud.hidden=true;guideHud.dir='rtl';
  const guideText=document.createElement('span'),stopGuide=document.createElement('button');
  stopGuide.textContent='بستن راهنما';stopGuide.onclick=()=>{guideTarget=null;marker.visible=false;guideHud.hidden=true;};
  guideHud.append(guideText,stopGuide);document.body.append(guideHud);
  function showFinder(){
    header('یافتن محصول دارای موجودی');
    const available=cartState.placementAvailability||{};
    const entries=Object.entries(available).filter(([,n])=>n>0);
    if(!entries.length){panel.append(document.createTextNode('جایگاه دارای موجودی آزاد ثبت نشده است.'));return;}
    for(const [id,n] of entries){
      const place=placementById.get(id),product=place&&byId.get(place.product_id);
      if(!product)continue;
      const button=document.createElement('button');button.className='primary finder-item';
      button.textContent=product.name+' · '+product.sku+' · '+place.shelf_id+' · '+fa(n)+' عدد';
      button.onclick=()=>{
        guideTarget=place;marker.position.set(place.position_x+place.side*.22,place.position_y+.24,place.position_z);
        marker.visible=true;guideHud.hidden=false;close();updateGuide();
      };
      panel.append(button);
    }
  }
  const forward=new THREE.Vector3();
  function updateGuide(){
    if(!guideTarget)return;
    camera.getWorldDirection(forward);
    const dx=guideTarget.position_x-camera.position.x,dz=guideTarget.position_z-camera.position.z;
    const distance=Math.hypot(dx,dz);
    const angle=Math.atan2(forward.x*dz-forward.z*dx,forward.x*dx+forward.z*dz);
    const arrow=distance<1.5?'●':Math.abs(angle)<.45?'↑':Math.abs(angle)>2.6?'↓':angle>0?'→':'←';
    const product=byId.get(guideTarget.product_id);
    const text=arrow+' '+product.name+' · '+fa(distance.toFixed(1))+' واحد فاصله';
    if(guideText.textContent!==text)guideText.textContent=text;
  }
  const finder=document.querySelector('#find-product');
  if(finder){finder.hidden=false;finder.onclick=showFinder;}
  const message=(text,error=false)=>{toast.textContent=text;toast.hidden=false;toast.classList.toggle('error',error);clearTimeout(timer);timer=setTimeout(()=>toast.hidden=true,3500)};
  function thumbnail(p){
    if(p.thumbnail)return p.thumbnail;
    const mini=new THREE.Scene();mini.background=new THREE.Color('#f2eedf');mini.add(new THREE.HemisphereLight('#fff8e9','#8e9c88',2.5));const light=new THREE.DirectionalLight('#fff5df',2.2);light.position.set(-3,9,5);mini.add(light);
    const placement=placements.find(v=>v.product_id===p.id),mat=new THREE.Matrix4();
    for(const mesh of productMeshes)mesh.userData.placementIds.forEach((id,i)=>{if(id!==placement?.id)return;mesh.getMatrixAt(i,mat);const item=new THREE.Mesh(mesh.geometry,mesh.material);item.applyMatrix4(mat);mini.add(item)});
    const pos=placement?new THREE.Vector3(placement.position_x,placement.position_y-.03,placement.position_z):new THREE.Vector3();
    const cam=new THREE.PerspectiveCamera(35,1,.01,10);cam.position.copy(pos).add(new THREE.Vector3((placement?.side||1)*.85,.18,.25));cam.lookAt(pos);
    const r=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});r.setSize(160,160);r.outputColorSpace=renderer.outputColorSpace;r.toneMapping=renderer.toneMapping;r.toneMappingExposure=renderer.toneMappingExposure;r.render(mini,cam);p.thumbnail=r.domElement.toDataURL();r.dispose();return p.thumbnail;
  }
  function header(title){panel.hidden=false;document.body.classList.add('panel-open');panel.replaceChildren();const h=document.createElement('div');h.className='panel-heading';const strong=document.createElement('strong');strong.textContent=title;const closeButton=document.createElement('button');closeButton.setAttribute('aria-label','بستن پنل');closeButton.textContent='×';closeButton.onclick=close;h.append(strong,closeButton);panel.append(h);}
  function close(){panel.hidden=true;document.body.classList.remove('panel-open');}
  function renderCart(state){
    updateShelves(state.placementAvailability);
    cartState=state;cart.clear();for(const row of state.items)cart.set(row.productId,row);
    document.querySelector('#cart-count').textContent=fa(state.totalQuantity);document.querySelector('#cart-summary').textContent=money(state.totalMinor,state.items.length?state.currency:'IRR');
    const icons=document.querySelector('#cart-icons');icons.replaceChildren();for(const row of state.items){const p=byId.get(row.productId);if(!p)continue;const button=document.createElement('button');button.className='cart-thumb';button.title=row.name;const img=document.createElement('img');img.src=thumbnail(p);img.alt=row.name;const badge=document.createElement('b');badge.textContent=fa(row.quantity);button.append(img,badge);button.onclick=showCart;icons.append(button);}
  }
  function renderComments(productId,comments){
    const list=panel.querySelector('#comment-list');if(!list)return;list.replaceChildren();
    for(const comment of comments){const el=document.createElement('p');el.className='comment';el.textContent=comment.text;const tag=document.createElement('small');tag.className='sample';tag.textContent=comment.is_demo?'نظر نمونه':'دیدگاه ثبت‌شده';el.append(document.createElement('br'),tag);list.append(el);}
  }
  async function loadComments(id){try{renderComments(id,await api.comments(id));}catch(error){message(error.message,true);}}
  function showProduct(p,placementId=null){
    selected=p;header('اطلاعات محصول');const head=document.createElement('div');head.className='product-head';const image=document.createElement('img');image.src=thumbnail(p);image.alt=p.name;const info=document.createElement('div');const brand=document.createElement('small');brand.textContent=p.brand;const name=document.createElement('h2');name.textContent=p.name;const sample=document.createElement('span');sample.className='sample';sample.textContent=p.demo?'محصول نمونهٔ فروشگاه':'';info.append(brand,name,sample);head.append(image,info);panel.append(head);
    const price=document.createElement('div');price.className='price-row';const amount=document.createElement('strong');amount.textContent=money(p.price,p.currency);price.append(amount);if(p.discount){const badge=document.createElement('span');badge.className='discount';badge.textContent=fa(p.discount)+'٪ تخفیف';const old=document.createElement('del');old.textContent=money(p.original,p.currency);price.append(badge,old);}panel.append(price);
    const description=document.createElement('p');description.className='description';description.textContent=p.description;panel.append(description);
    const stockInfo=document.createElement('p');stockInfo.className='sample';stockInfo.textContent='در حال دریافت اطلاعات سری تولید…';panel.append(stockInfo);
    api.stockPlan(p.id).then(plan=>{if(!stockInfo.isConnected)return;const first=plan.allocations[0];stockInfo.textContent=first?`سری پیشنهادی برای فروش: ${first.batch_number||first.batch_id} · انقضا: ${first.expiry_date} (${first.calendar_type==='JALALI'?'شمسی':'میلادی'})`:'موجودی دارای تاریخ انقضای معتبر ثبت نشده است.';}).catch(()=>{if(stockInfo.isConnected)stockInfo.textContent='دریافت اطلاعات سری تولید ممکن نشد.';});
    const add=document.createElement('button');add.id='add-cart';add.className='primary';add.textContent='افزودن به سبد خرید ＋';add.onclick=()=>mutateCart(async()=>{const state=await api.addCartItem(p.id,1,placementId);renderCart(state);message(p.name+' به سبد خرید اضافه شد ✓');});panel.append(add);
    const section=document.createElement('section');section.id='comments';const title=document.createElement('h3');title.textContent='دیدگاه‌های '+p.name;const sampleNote=document.createElement('small');sampleNote.className='sample';sampleNote.textContent='نظرات نمونه از داده‌های نمایشی مشخص شده‌اند';const list=document.createElement('div');list.id='comment-list';const form=document.createElement('form');form.id='comment-form';const label=document.createElement('label');label.htmlFor='comment-input';label.textContent='دیدگاه شما';const input=document.createElement('textarea');input.id='comment-input';input.required=true;input.maxLength=300;input.placeholder='دیدگاه خود را بنویسید…';const submit=document.createElement('button');submit.type='submit';submit.textContent='ثبت دیدگاه';form.append(label,input,submit);section.append(title,sampleNote,list,form);panel.append(section);
    form.onsubmit=async e=>{e.preventDefault();submit.disabled=true;try{await api.addComment(p.id,input.value.trim());input.value='';await loadComments(p.id);message('دیدگاه ثبت شد ✓');}catch(error){message(error.message,true);}finally{submit.disabled=false;}};
    loadComments(p.id);
  }
  async function showCart(){
    header('سبد خرید شما');const content=document.createElement('div');content.id='cart-content';panel.append(content);const state=cartState;
    if(!state.items.length){content.textContent='سبد خرید خالی است.';return;}
    for(const row of state.items){const p=byId.get(row.productId);const item=document.createElement('section');item.className='cart-row';const head=document.createElement('div');head.className='cart-product';const img=document.createElement('img');img.src=p?thumbnail(p):'';img.alt=row.name;const info=document.createElement('div');const name=document.createElement('h3');name.textContent=row.name;const brand=document.createElement('small');brand.textContent=row.brand;const unit=document.createElement('p');unit.textContent='قیمت واحد: '+money(row.unitPriceMinor);info.append(name,brand,unit);head.append(img,info);
      const controls=document.createElement('div');controls.className='quantity';const update=delta=>mutateCart(async()=>{const latest=cartState.items.find(v=>v.productId===row.productId);if(!latest)return;const quantity=delta===0?0:latest.quantity+delta;const result=quantity===0?await api.deleteCartItem(row.productId):await api.setCartItem(row.productId,quantity);renderCart(result);showCart();});
      const minus=document.createElement('button');minus.textContent='−';minus.setAttribute('aria-label','کاهش تعداد');minus.onclick=()=>update(-1);const qty=document.createElement('b');qty.textContent=fa(row.quantity);const plus=document.createElement('button');plus.textContent='＋';plus.setAttribute('aria-label','افزایش تعداد');plus.onclick=()=>update(1);const remove=document.createElement('button');remove.className='remove';remove.textContent='حذف';remove.onclick=()=>update(0);controls.append(minus,qty,plus,remove);
      const subtotal=document.createElement('p');subtotal.textContent='جمع این محصول '+money(row.subtotalMinor);item.append(head,controls,subtotal);content.append(item);
    }
    const total=document.createElement('div');total.className='cart-total';const label=document.createElement('span');label.textContent='جمع کل ('+fa(state.totalQuantity)+' کالا)';const amount=document.createElement('strong');amount.textContent=money(state.totalMinor,state.currency);total.append(label,amount);content.append(total);const note=document.createElement('p');note.className='sample';note.textContent='نمونهٔ تعاملی · بدون پرداخت آنلاین';content.append(note);
  }
  function mutateCart(operation){cartQueue=cartQueue.then(operation).catch(error=>message(error.message,true));return cartQueue;}
  const ray=new THREE.Raycaster();
  function pick(x,y){
    const rect=renderer.domElement.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2((x-rect.left)/rect.width*2-1,-(y-rect.top)/rect.height*2+1),camera);
    for(const hit of ray.intersectObjects(productMeshes,false)){
      const placementId=hit.object.userData.placementIds?.[hit.instanceId];
      const placement=placementById.get(placementId),product=placement&&byId.get(placement.product_id);
      if(!product||hit.distance>=4)continue;
      if(!placementHasStock(placementId))continue;
      showProduct(product,placementId);return product.id;
    }
    return null;
  }
  document.querySelector('#cart-open').onclick=showCart;document.querySelector('#cart-summary').onclick=showCart;
  function applyHeartbeat(state){
    const changed=JSON.stringify(state.placementAvailability)!==JSON.stringify(cartState.placementAvailability)
      || JSON.stringify(state.items)!==JSON.stringify(cartState.items);
    if(changed)renderCart(state);else cartState=state;
    if(state.reservationResumed){
      message(state.adjustedItems?.length?'رزرو منقضی شد و تعداد سبد با موجودی آزاد تنظیم شد.':'رزرو قبلی منقضی شده بود و موجودی دوباره رزرو شد.',true);
      if(!panel.hidden&&panel.querySelector('#cart-content'))showCart();
    }
  }
  let pagePresent=true,heartbeatPending=false;
  function heartbeat(){
    if(!pagePresent||document.visibilityState!=='visible'||!navigator.onLine||heartbeatPending)return;
    heartbeatPending=true;
    cartQueue=cartQueue.then(async()=>{
      if(!pagePresent||document.visibilityState!=='visible')return;
      try{applyHeartbeat(await api.heartbeat());}catch{}
    }).finally(()=>{heartbeatPending=false;});
  }
  const heartbeatTimer=setInterval(heartbeat,30000);
  document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')heartbeat();});
  window.addEventListener('pagehide',()=>{pagePresent=false;});
  window.addEventListener('pageshow',()=>{pagePresent=true;heartbeat();});
  window.addEventListener('online',heartbeat);
  renderCart(initialCart);applyHeartbeat(initialCart);
  return {pick,showProduct,showCart,close,cart,thumbnail,updateGuide,get selected(){return selected;},get placements(){return placementById;}};
}
