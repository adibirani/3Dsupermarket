import { API_BASE_URL, CART_STORAGE_KEY } from './config.js';

function getCartId() {
  let id = localStorage.getItem(CART_STORAGE_KEY);
  if (!id) { id = crypto.randomUUID(); localStorage.setItem(CART_STORAGE_KEY, id); }
  return id;
}
const cartId = getCartId();

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: { 'Content-Type': 'application/json', ...(path.startsWith('/api/v1/cart') ? { 'X-Cart-Id': cartId } : {}), ...options.headers },
    });
  } catch {
    throw new Error('ارتباط با سرور فروشگاه برقرار نشد. سرور پایتون را اجرا کنید.');
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const messages = {'Product not found':'محصول پیدا نشد.', 'Cart item not found':'کالا در سبد پیدا نشد.', 'Comment cannot be blank':'دیدگاه نمی‌تواند خالی باشد.', 'Cart quantity limit exceeded':'تعداد کالا از حد مجاز بیشتر است.', 'Insufficient stock':'موجودی کافی نیست.'};
    throw new Error(messages[body.detail] || `خطای سرور (${response.status})`);
  }
  return response.json();
}

export const api = {
  request,
  async bootstrap() {
    const [, products, placements, cart] = await Promise.all([
      request('/api/v1/health'), request('/api/v1/products'), request('/api/v1/store/placements'),
      document.visibilityState === 'visible' && navigator.onLine
        ? request('/api/v1/cart/heartbeat', { method: 'POST' }) : request('/api/v1/cart'),
    ]);
    return { products, placements, cart };
  },
  heartbeat: () => request('/api/v1/cart/heartbeat', { method: 'POST' }),
  comments: id => request(`/api/v1/products/${encodeURIComponent(id)}/comments`),
  stockPlan: id => request(`/api/v1/products/${encodeURIComponent(id)}/stock-plan`),
  addComment: (id, text) => request(`/api/v1/products/${encodeURIComponent(id)}/comments`, { method: 'POST', body: JSON.stringify({ text }) }),
  addCartItem: (productId, quantity = 1, placementId = null) => request('/api/v1/cart/items', { method: 'POST', body: JSON.stringify({ productId, quantity, placementId }) }),
  setCartItem: (productId, quantity) => request(`/api/v1/cart/items/${encodeURIComponent(productId)}`, { method: 'PATCH', body: JSON.stringify({ quantity }) }),
  deleteCartItem: productId => request(`/api/v1/cart/items/${encodeURIComponent(productId)}`, { method: 'DELETE' }),
};
