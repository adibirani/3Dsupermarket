import { API_BASE_URL } from './config.js';
import { groupProductLocations } from './placement-locations.js';

const $ = id => document.getElementById(id);
const form = $('product-form');
const batchForm = $('batch-form');
const fields = form.elements;
const numberFormat = new Intl.NumberFormat('fa-IR');
const apiOverride = new URLSearchParams(location.search).get('api');
if (apiOverride) document.querySelector('.back').href = 'index.html?' + new URLSearchParams({ api: apiOverride });
const messages = {
  'Product ID, SKU or barcode already exists': 'شناسه، SKU یا بارکد تکراری است.',
  'Product barcode already exists': 'این بارکد قبلاً ثبت شده است.',
  'Sale price cannot exceed base price': 'قیمت فروش نباید بیشتر از قیمت پایه باشد.',
  'Cannot change calendar after batches have been recorded': 'تقویم محصول دارای سری تولید قابل تغییر نیست.',
  'Cannot change category while product has a shelf position': 'برای تغییر دسته‌بندی، از بخش پیشنهاد جایگاه استفاده کنید.',
  'Invalid placement category': 'یک دسته‌بندی از فهرست انتخاب کنید.',
  'Shelf position is no longer available': 'این جایگاه دیگر آزاد نیست. پیشنهادها را دوباره بررسی کنید.',
  "Use the product's assigned stock position": 'موجودی همه سری‌ها باید در جایگاه تخصیص‌یافته ثبت شود.',
  'Product not found': 'محصول یافت نشد.'
};
let products = [];
let stockSummary;
let productLocations;
let selected = null;
let selectionVersion = 0;
let batchesReady = false;
let hasBatches = false;
let stockPlacementId = null;
let placementStock = new Map();
let categories = [];
let placementRequest = 0;
let previewRequest = 0;

async function loadCategories() {
  try {
    categories = await request('/placement-categories');
    for (const select of [fields.category, $('placement-category')]) {
      select.replaceChildren(new Option('انتخاب دسته‌بندی', ''));
      for (const category of categories) select.add(new Option(category, category));
    }
  } catch (error) {
    notice(error.message, true);
  }
}

function normalizeYeh(value) {
  return value.replace(/ي/g, 'ی');
}

function normalizeOperatorInput(event) {
  const input = event.target;
  if (event.isComposing || !(input instanceof HTMLInputElement || input instanceof HTMLTextAreaElement)) return;
  const value = normalizeYeh(input.value);
  if (value === input.value) return;
  const start = input.selectionStart;
  const end = input.selectionEnd;
  const direction = input.selectionDirection;
  input.value = value;
  if (start !== null && end !== null) input.setSelectionRange(start, end, direction || 'none');
}

document.addEventListener('input', normalizeOperatorInput, true);
document.addEventListener('compositionend', normalizeOperatorInput, true);

function normalize(value) {
  return normalizeYeh(String(value)).replace(/[۰-۹٠-٩]/g, digit => {
    const code = digit.charCodeAt(0);
    return String(code >= 1776 ? code - 1776 : code - 1632);
  }).replace(/ك/g, 'ک').trim();
}

function integer(value, optional = false) {
  const clean = normalize(value).replace(/[,٬\s]/g, '');
  if (!clean && optional) return null;
  if (!/^\d+$/.test(clean) || !Number.isSafeInteger(Number(clean))) {
    throw new Error('مقدار عددی معتبر وارد کنید.');
  }
  return Number(clean);
}

function notice(message, error = false) {
  const el = $('notice');
  el.textContent = message;
  el.className = error ? 'notice error' : 'notice';
  el.hidden = false;
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(API_BASE_URL.replace(/\/$/, '') + '/api/v1' + path, {
      ...options,
      headers: { 'Content-Type': 'application/json', ...options.headers }
    });
  } catch {
    throw new Error('ارتباط با سرور برقرار نشد. سرور پایتون را بررسی کنید.');
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    const message = Array.isArray(detail) ? detail.map(item => item.msg).join('، ') : detail;
    throw new Error(typeof message === 'string' ? messages[message] || message : 'درخواست انجام نشد (' + response.status + ').');
  }
  return body;
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function renderList() {
  const query = normalize($('search').value).toLowerCase();
  const matches = products.filter(p => normalize(p.name).toLowerCase().includes(query) ||
    normalize(p.barcode || '').includes(query));
  const list = $('product-list');
  list.replaceChildren();
  $('list-status').textContent = matches.length ? numberFormat.format(matches.length) + ' محصول' : 'محصولی یافت نشد.';
  for (const product of matches) {
    const item = element('button', undefined, 'product-card');
    item.type = 'button';
    item.setAttribute('aria-pressed', String(selected?.id === product.id));
    item.append(element('strong', product.name));
    item.append(element('span', [product.brand, product.category].filter(Boolean).join(' · ') || 'بدون دسته‌بندی', 'muted'));
    item.append(element('span', 'بارکد: ' + (product.barcode || '—'), 'muted'));
    item.append(element('span', 'SKU: ' + product.sku, 'muted'));
    item.append(element('span', numberFormat.format(product.sale_price_minor) + ' ریال', 'price'));
    const stock = stockSummary === undefined ? 'در حال دریافت…' : stockSummary === null ? 'خطا در دریافت' :
      Object.hasOwn(stockSummary, product.id) ? numberFormat.format(stockSummary[product.id]) + ' عدد' : 'ثبت نشده';
    item.append(element('span', 'موجودی ' + stock, 'stock-count'));
    const locations = productLocations?.get(product.id);
    if (locations?.length) {
      item.append(element('span', locationLabel(locations[0]) +
        (locations.length > 1 ? ' · ' + numberFormat.format(locations.length) + ' موقعیت' : ''), 'muted'));
    }
    item.addEventListener('click', () => selectProduct(product));
    list.append(item);
  }
}

function locationLabel(location) {
  const parts = ['قفسه ' + location.shelf];
  if (location.row !== null) parts.push('ردیف ' + numberFormat.format(location.row));
  if (location.slot !== null) parts.push('موقعیت ' + numberFormat.format(location.slot));
  parts.push(location.side > 0 ? 'سمت +X' : 'سمت −X');
  return parts.join(' · ');
}

function renderLocations(product) {
  const list = $('location-list');
  list.replaceChildren();
  if (productLocations === undefined || productLocations === null) {
    $('location-status').textContent = productLocations === undefined ? 'در حال دریافت موقعیت‌ها…' : 'دریافت موقعیت‌ها ناموفق بود. فهرست را تازه‌سازی کنید.';
    return;
  }
  const locations = productLocations.get(product.id) || [];
  $('location-status').textContent = locations.length
    ? 'ردیف از پایین به بالا و موقعیت از انتهای فروشگاه به سمت ورودی شماره‌گذاری شده است. مختصات بر حسب واحد صحنه‌اند.'
    : 'برای این محصول جایگاهی ثبت نشده است.';
  const coords = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 3 });
  for (const location of locations) {
    const detail = element('details', undefined, 'location-row');
    detail.append(element('summary', locationLabel(location) + ' · ' + numberFormat.format(location.placements.length) + ' جایگاه'));
    for (const placement of location.placements) {
      const position = ['x', 'y', 'z'].map(axis => axis.toUpperCase() + ' ' + coords.format(placement['position_' + axis])).join(' · ');
      detail.append(element('p', placement.id + ' — ' + position, 'muted'));
    }
    list.append(detail);
  }
}

function clearPreview() {
  previewRequest++;
  $('placement-preview').hidden = true;
  $('placement-preview').replaceChildren();
}

async function showPreview(product, version, category, option) {
  const ticket = ++previewRequest;
  const panel = $('placement-preview');
  panel.hidden = false;
  panel.replaceChildren(element('p', 'در حال دریافت پیش‌نمایش…', 'muted'));
  try {
    const query = new URLSearchParams({group: option.group, category});
    const data = await request('/products/' + encodeURIComponent(product.id) + '/placement-preview?' + query);
    if (version !== selectionVersion || ticket !== previewRequest) return;
    const {drawShelfPreview} = await import('./shelf-preview.js');
    if (version !== selectionVersion || ticket !== previewRequest) return;
    panel.replaceChildren(element('h3', 'پیش‌نمایش جایگاه پیشنهادی'),
      element('p', locationLabel({...data, slot: data.slot}), 'muted'));
    const canvas = element('canvas');
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', 'نمای بازسازی‌شده قفسه با جایگاه پیشنهادی در مرکز');
    await drawShelfPreview(canvas, data);
    if (version !== selectionVersion || ticket !== previewRequest) return;
    panel.append(canvas, element('p', 'نمای بازسازی‌شده از جایگاه‌های ثبت‌شده؛ کادر طلایی محل پیشنهادی است.', 'muted'));
    const confirm = element('button', 'تأیید و ثبت جایگاه');
    confirm.type = 'button';
    confirm.onclick = async () => {
      confirm.disabled = true;
      try {
        await request('/products/' + encodeURIComponent(product.id) + '/placement', {
          method: 'POST', body: JSON.stringify({group: option.group, category})
        });
        notice('دسته‌بندی و جایگاه ثبت شدند. فروشگاه سه‌بعدی را تازه‌سازی کنید.');
        await loadProducts();
        const updated = await request('/products/' + encodeURIComponent(product.id));
        if (version === selectionVersion) await selectProduct(updated);
      } catch (error) {
        notice(error.message, true);
        if (version === selectionVersion) await loadPlacementOptions(product, version);
      }
    };
    panel.append(confirm);
    panel.scrollIntoView({behavior: 'smooth', block: 'center'});
  } catch (error) {
    if (version === selectionVersion && ticket === previewRequest) panel.replaceChildren(element('p', error.message, 'muted'));
  }
}

async function loadPlacementOptions(product, version) {
  const status = $('placement-status');
  const list = $('placement-options');
  const ticket = ++placementRequest;
  const category = $('placement-category').value;
  list.replaceChildren();
  clearPreview();
  status.textContent = 'در حال بررسی جایگاه‌های مناسب…';
  try {
    const query = category ? '?' + new URLSearchParams({category}) : '';
    const options = await request('/products/' + encodeURIComponent(product.id) + '/placement-options' + query);
    if (version !== selectionVersion || ticket !== placementRequest) return;
    stockPlacementId = options.stockPlacementId || null;
    if (options.existing.length) {
      status.textContent = options.existing.length > 1 ? 'این محصول جایگاه‌های قدیمی متعدد دارد.' :
        'این محصول جایگاه دارد. سری‌های آن در همان محل ثبت می‌شوند.';
      if (stockPlacementId) {
        const stocks = await request('/store/placements/' + encodeURIComponent(stockPlacementId) + '/stock');
        if (version !== selectionVersion || ticket !== placementRequest) return;
        placementStock = new Map(stocks.map(row => [row.batch_id, row.quantity]));
      }
    }
    if (!category) {
      status.textContent = 'دسته‌بندی جایگاه را انتخاب کنید.';
      return;
    }
    if (!options.suggestions.length) {
      status.textContent = 'جایگاه نمایشیِ خالی و سازگار با دسته‌بندی پیدا نشد.';
      return;
    }
    status.textContent = 'پیشنهادها از نزدیک‌ترین جایگاه‌های دسته‌بندی هستند. تخصیص، جای محصول نمایشی بدون موجودی را می‌گیرد.';
    for (const [index, option] of options.suggestions.entries()) {
      const row = element('div', undefined, 'batch-row');
      row.append(element('span', (index === 0 ? 'پیشنهاد اول · ' : '') +
        locationLabel({shelf: option.shelf, row: option.row, slot: option.slot, side: option.side})));
    const button = element('button', 'پیش‌نمایش جایگاه', 'secondary');
      button.type = 'button';
      button.onclick = () => showPreview(product, version, category, option);
      row.append(button);
      list.append(row);
    }
  } catch (error) {
    if (version === selectionVersion) {
      stockPlacementId = null;
      status.textContent = error.message;
    }
  }
}

async function loadProducts() {
  $('list-status').textContent = 'در حال دریافت محصولات…';
  $('retry').hidden = true;
  stockSummary = undefined;
  productLocations = undefined;
  try {
    const [catalog, stock, placements] = await Promise.all([
      request('/products'),
      request('/products/stock-summary').catch(() => null),
      request('/store/placements').catch(() => null)
    ]);
    products = catalog;
    stockSummary = stock;
    productLocations = placements ? groupProductLocations(placements) : null;
    renderList();
    if (selected) renderLocations(selected);
    return true;
  } catch (error) {
    $('list-status').textContent = error.message;
    $('retry').hidden = false;
    return false;
  }
}

function discount() {
  try {
    const base = integer(fields.base_price_minor.value);
    const sale = integer(fields.sale_price_minor.value);
    $('discount').textContent = base && sale <= base
      ? 'تخفیف تقریبی ' + numberFormat.format(Math.round((base - sale) * 100 / base)) + '٪'
      : sale > base ? 'قیمت فروش نباید بیشتر از قیمت پایه باشد.' : 'بدون تخفیف';
  } catch {
    $('discount').textContent = 'درصد تخفیف پس از ورود قیمت‌ها نمایش داده می‌شود.';
  }
}

function fillForm(product) {
  form.reset();
  for (const option of [...fields.category.options]) {
    if (option.dataset.legacy) option.remove();
  }
  if (product?.category && !categories.includes(product.category)) {
    const option = new Option(product.category + ' (قدیمی)', product.category);
    option.dataset.legacy = 'true';
    fields.category.add(option);
  }
  for (const key of ['name', 'brand', 'category', 'barcode', 'weight_or_volume', 'description',
    'shelf_life_text', 'base_price_minor', 'sale_price_minor', 'date_calendar']) {
    fields[key].value = product?.[key] ?? (key === 'date_calendar' ? 'JALALI' : '');
  }
  $('form-title').textContent = product ? 'ویرایش محصول' : 'محصول جدید';
  $('sku').textContent = product ? product.sku : 'شناسه و SKU خودکار';
  $('save-product').textContent = product ? 'ذخیره تغییرات' : 'ثبت محصول';
  discount();
}

function newProduct() {
  selectionVersion++;
  selected = null;
  batchesReady = false;
  fields.date_calendar.disabled = false;
  $('batch-panel').hidden = true;
  $('location-panel').hidden = true;
  fillForm(null);
  renderList();
  fields.name.focus();
}

async function selectProduct(product) {
  const version = ++selectionVersion;
  selected = product;
  batchesReady = false;
  hasBatches = false;
  stockPlacementId = null;
  placementStock = new Map();
  $('placement-category').value = categories.includes(product.category) ? product.category : '';
  fillForm(product);
  fields.date_calendar.disabled = true;
  $('batch-panel').hidden = false;
  $('location-panel').hidden = false;
  renderLocations(product);
  $('batch-list').replaceChildren();
  batchForm.reset();
  $('save-batch').disabled = false;
  renderList();
  await loadPlacementOptions(product, version);
  await loadBatches(product.id, version);
}

async function loadBatches(id, version) {
  $('batch-status').textContent = 'در حال دریافت سری‌ها…';
  try {
    const batches = await request('/products/' + encodeURIComponent(id) + '/batches');
    if (version !== selectionVersion) return;
    batchesReady = true;
    hasBatches = batches.length > 0;
    fields.date_calendar.disabled = hasBatches;
    $('batch-status').textContent = hasBatches ? numberFormat.format(batches.length) + ' سری' : 'هنوز سری تولیدی ثبت نشده است.';
    const list = $('batch-list');
    list.replaceChildren();
    for (const batch of batches) {
      const row = element('div', undefined, 'batch-row');
      row.append(element('strong', batch.batch_number || 'سری ' + numberFormat.format(batch.id)));
      row.append(element('span', 'تولید: ' + batch.production_date + ' · انقضا: ' + (batch.expiry_date || '—')));
      if (batch.expiry_date_source) row.append(element('span', batch.expiry_date_source === 'packaging' ? 'انقضای بسته' : 'انقضای محاسبه‌شده', 'muted'));
      if (stockPlacementId) {
        const input = element('input');
        input.type = 'text';input.inputMode = 'numeric';input.value = String(placementStock.get(batch.id) ?? 0);
        input.setAttribute('aria-label', 'موجودی سری ' + (batch.batch_number || batch.id));
        const save = element('button', 'ثبت موجودی', 'secondary');save.type = 'button';
        const place = stockPlacementId;
        save.onclick = async () => {
          try {
            const quantity = integer(input.value);
            save.disabled = true;
            await request('/store/placements/' + encodeURIComponent(place) + '/stock/' + batch.id, {
              method: 'PUT', body: JSON.stringify({quantity})
            });
            placementStock.set(batch.id, quantity);
            notice('موجودی سری در جایگاه مشترک ثبت شد.');
            await loadProducts();
          } catch (error) { notice(error.message, true); }
          finally { save.disabled = false; }
        };
        row.append(input, save);
      }
      list.append(row);
    }
  } catch (error) {
    if (version === selectionVersion) $('batch-status').textContent = error.message;
  }
}

form.addEventListener('input', discount);
form.addEventListener('submit', async event => {
  event.preventDefault();
  const current = selected;
  const version = selectionVersion;
  const button = $('save-product');
  try {
    const data = {};
    for (const key of ['name', 'brand', 'category', 'barcode', 'weight_or_volume', 'description']) {
      const value = fields[key].value.trim();
      data[key] = ['category', 'barcode', 'weight_or_volume'].includes(key) ? value || null : value;
    }
    if (!data.name) throw new Error('نام محصول را وارد کنید.');
    data.base_price_minor = integer(fields.base_price_minor.value);
    data.sale_price_minor = integer(fields.sale_price_minor.value);
    data.shelf_life_text = fields.shelf_life_text.value.trim() || null;
    if (data.sale_price_minor > data.base_price_minor) throw new Error('قیمت فروش نباید بیشتر از قیمت پایه باشد.');
    if (!current || (batchesReady && !hasBatches)) data.date_calendar = fields.date_calendar.value;
    if (!current) { data.currency = 'IRR'; data.demo = false; }
    button.disabled = true;
    const saved = await request('/products' + (current ? '/' + encodeURIComponent(current.id) : ''), {
      method: current ? 'PATCH' : 'POST', body: JSON.stringify(data)
    });
    await loadProducts();
    if (version === selectionVersion) await selectProduct(saved);
    notice('محصول ذخیره شد.');
  } catch (error) {
    notice(error.message, true);
  } finally {
    button.disabled = false;
  }
});

batchForm.addEventListener('submit', async event => {
  event.preventDefault();
  if (!selected) return;
  const id = selected.id;
  const version = selectionVersion;
  const button = $('save-batch');
  try {
    const data = {
      batch_number: batchForm.elements.batch_number.value.trim() || null,
      production_date: normalize(batchForm.elements.production_date.value),
      expiry_date: normalize(batchForm.elements.expiry_date.value) || null
    };
    button.disabled = true;
    await request('/products/' + encodeURIComponent(id) + '/batches', { method: 'POST', body: JSON.stringify(data) });
    batchForm.reset();
    notice('سری تولید ثبت شد.');
    let updated;
    try {
      updated = await request('/products/' + encodeURIComponent(id));
    } catch (error) {
      notice('سری ثبت شد، اما دریافت مجدد محصول انجام نشد. ' + error.message, true);
      if (version === selectionVersion) await loadBatches(id, version);
      return;
    }
    products = products.map(p => p.id === id ? updated : p);
    if (version === selectionVersion) await selectProduct(updated);
    else renderList();
  } catch (error) {
    notice(error.message, true);
  } finally {
    button.disabled = false;
  }
});

$('search').addEventListener('input', renderList);
$('new-product').addEventListener('click', newProduct);
$('retry').addEventListener('click', loadProducts);
$('refresh-stock').addEventListener('click', loadProducts);
$('placement-category').addEventListener('change', () => {
  if (selected) loadPlacementOptions(selected, selectionVersion);
});
$('reload-batches').addEventListener('click', () => {
  if (selected) loadBatches(selected.id, selectionVersion);
});
await loadCategories();
fillForm(null);
await loadProducts();
