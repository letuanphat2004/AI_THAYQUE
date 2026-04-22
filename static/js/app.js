/* ══════════════════════════════════════════
   ShopAI — Frontend Logic
   ══════════════════════════════════════════ */

let cartCount = 0;

// ── SEARCH ──────────────────────────────────────────────
async function doSearch() {
  const q = document.getElementById('searchInput').value.trim();
  if (!q) return;

  showSection('searchSection');
  document.getElementById('searchResults').innerHTML = loadingSkeleton(6);

  const res = await fetch('/api/search', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query: q }),
  });
  const data = await res.json();

  renderProducts('searchResults', data.results);

  if (data.rag_message) {
    const box = document.getElementById('ragSuggest');
    document.getElementById('ragMessage').textContent = data.rag_message;
    box.classList.remove('hidden');
  }

  renderProducts('aiSuggestions', data.suggestions);
}

function closeSearch() {
  document.getElementById('searchSection').classList.add('hidden');
}

// ── CATEGORY FILTER ─────────────────────────────────────
async function filterCategory(cat, btn) {
  document.querySelectorAll('.cat-tab').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');

  const url = cat ? `/api/products?category=${encodeURIComponent(cat)}` : '/api/products';
  const res  = await fetch(url);
  const data = await res.json();
  renderProducts('productGrid', data.products);
}

// ── PRODUCT VIEW ─────────────────────────────────────────
function viewProduct(pid, name, cat) {
  fetch('/api/add_to_cart', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ product_id: pid }),
  });
  // Just log a view — could open a modal in a real app
}

// ── ADD TO CART ──────────────────────────────────────────
async function addToCart(pid, name) {
  const res  = await fetch('/api/add_to_cart', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ product_id: pid }),
  });
  const data = await res.json();

  cartCount = data.cart_count;
  document.getElementById('cartCount').textContent = cartCount;
  showToast(`🛒 ${data.message}`);

  // Show similar products in cart panel
  if (data.similar && data.similar.length > 0) {
    const recSection = document.getElementById('cartRec');
    const grid = document.getElementById('cartRecGrid');
    grid.innerHTML = '';
    data.similar.slice(0, 4).forEach(p => {
      grid.innerHTML += miniCard(p);
    });
    recSection.classList.remove('hidden');
  }

  // Refresh cart
  loadCart();
  openCart();
}

// ── CART ─────────────────────────────────────────────────
function openCart() {
  document.getElementById('cartOverlay').classList.remove('hidden');
  document.getElementById('cartSidebar').classList.add('open');
  loadCart();
}
function closeCart() {
  document.getElementById('cartOverlay').classList.add('hidden');
  document.getElementById('cartSidebar').classList.remove('open');
}

async function loadCart() {
  const res  = await fetch('/api/cart');
  const data = await res.json();
  const el   = document.getElementById('cartItems');

  if (data.items.length === 0) {
    el.innerHTML = '<div class="empty-msg"><i class="fas fa-shopping-cart"></i><p>Giỏ hàng trống</p></div>';
    document.getElementById('cartTotal').textContent = '$0.00';
    return;
  }

  el.innerHTML = data.items.map(p => `
    <div class="cart-item">
      <img src="${p.image_url}" alt="${p.name}" onerror="this.src='https://picsum.photos/seed/${p.product_id}/60/60'"/>
      <div class="cart-item-info">
        <h5>${p.name}</h5>
        <span>$${parseFloat(p.price).toFixed(2)}</span>
      </div>
      <button class="cart-item-remove" onclick="removeFromCart('${p.product_id}')">
        <i class="fas fa-trash"></i>
      </button>
    </div>
  `).join('');

  document.getElementById('cartTotal').textContent = `$${data.total.toFixed(2)}`;
  document.getElementById('cartCount').textContent = data.items.length;
  cartCount = data.items.length;
}

async function removeFromCart(pid) {
  await fetch('/api/cart/remove', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ product_id: pid }),
  });
  loadCart();
}

// ── AI RECOMMENDATIONS ───────────────────────────────────
async function loadRecommendations() {
  showSection('recSection');
  document.getElementById('recGrid').innerHTML = loadingSkeleton(8);

  const res  = await fetch('/api/recommendations');
  const data = await res.json();
  renderProducts('recGrid', data.recommendations);
}

// ── CHAT ─────────────────────────────────────────────────
function toggleChat() {
  const panel = document.getElementById('chatPanel');
  const badge = document.getElementById('chatBadge');
  panel.classList.toggle('hidden');
  badge.classList.add('hidden');
}

function clearChat() {
  const msgs = document.getElementById('chatMessages');
  msgs.innerHTML = `
    <div class="msg bot-msg">
      <div class="msg-avatar"><i class="fas fa-robot"></i></div>
      <div class="msg-content">
        <p>Xin chào lại! Tôi có thể giúp gì cho bạn? 😊</p>
        <div class="quick-actions">
          <button onclick="sendQuick('Gợi ý sản phẩm hot')">🔥 Sản phẩm hot</button>
          <button onclick="sendQuick('Tìm Electronics')">💻 Electronics</button>
          <button onclick="sendQuick('Gợi ý cho tôi')">✨ Gợi ý cá nhân</button>
        </div>
      </div>
    </div>`;
}

function sendQuick(text) {
  document.getElementById('chatInput').value = text;
  sendChat();
}

async function sendChat() {
  const input = document.getElementById('chatInput');
  const msg   = input.value.trim();
  if (!msg) return;

  appendUserMsg(msg);
  input.value = '';
  showTyping(true);

  try {
    const res  = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: msg }),
    });
    const data = await res.json();
    showTyping(false);
    appendBotMsg(data.reply, data.products);
  } catch (e) {
    showTyping(false);
    appendBotMsg('Xin lỗi, có lỗi xảy ra. Vui lòng thử lại!', []);
  }
}

function appendUserMsg(text) {
  const msgs = document.getElementById('chatMessages');
  const now  = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
  msgs.innerHTML += `
    <div class="msg user-msg">
      <div class="msg-avatar"><i class="fas fa-user"></i></div>
      <div class="msg-content">
        <p>${escHtml(text)}</p>
        <div class="msg-time">${now}</div>
      </div>
    </div>`;
  scrollChat();
}

function appendBotMsg(text, products) {
  const msgs = document.getElementById('chatMessages');
  const now  = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });

  let prodsHtml = '';
  if (products && products.length > 0) {
    prodsHtml = `<div class="chat-products">${
      products.slice(0, 3).map(p => `
        <div class="chat-prod-card" onclick="addToCart('${p.product_id}','${p.name}')">
          <img src="${p.image_url || `https://picsum.photos/seed/${p.product_id}/80/80`}"
               alt="${p.name}"
               onerror="this.src='https://picsum.photos/seed/default/80/80'"/>
          <div class="chat-prod-info">
            <h5>${p.name}</h5>
            <span>$${parseFloat(p.price || 0).toFixed(2)}</span>
            <button class="chat-prod-btn">+ Giỏ hàng</button>
          </div>
        </div>`).join('')
    }</div>`;
  }

  msgs.innerHTML += `
    <div class="msg bot-msg">
      <div class="msg-avatar"><i class="fas fa-robot"></i></div>
      <div class="msg-content">
        <p>${escHtml(text)}</p>
        ${prodsHtml}
        <div class="msg-time">${now}</div>
      </div>
    </div>`;
  scrollChat();
}

function showTyping(show) {
  document.getElementById('typingIndicator').classList.toggle('hidden', !show);
  if (show) scrollChat();
}

function scrollChat() {
  const msgs = document.getElementById('chatMessages');
  setTimeout(() => { msgs.scrollTop = msgs.scrollHeight; }, 50);
}

// ── HELPERS ──────────────────────────────────────────────
function renderProducts(containerId, products) {
  const el = document.getElementById(containerId);
  if (!products || products.length === 0) {
    el.innerHTML = '<div class="empty-msg"><i class="fas fa-box-open"></i><p>Không tìm thấy sản phẩm</p></div>';
    return;
  }
  el.innerHTML = products.map(p => `
    <div class="product-card" onclick="viewProduct('${p.product_id}','${p.name}','${p.category}')">
      <div class="product-img">
        <img src="${p.image_url || `https://picsum.photos/seed/${p.product_id}/300/300`}"
             alt="${p.name}" loading="lazy"
             onerror="this.src='https://picsum.photos/seed/default/300/300'"/>
        <span class="badge-cat">${p.category}</span>
      </div>
      <div class="product-body">
        <h4>${p.name}</h4>
        <div class="product-meta">
          <span class="price">$${parseFloat(p.price || 0).toFixed(2)}</span>
          <span class="rating"><i class="fas fa-star"></i> ${p.rating || '4.0'}</span>
        </div>
        <button class="btn-cart" onclick="event.stopPropagation();addToCart('${p.product_id}','${p.name}')">
          <i class="fas fa-cart-plus"></i> Thêm vào giỏ
        </button>
      </div>
    </div>`).join('');
}

function miniCard(p) {
  return `<div class="mini-card" onclick="addToCart('${p.product_id}','${p.name}')">
    <img src="${p.image_url || `https://picsum.photos/seed/${p.product_id}/120/120`}"
         alt="${p.name}" onerror="this.src='https://picsum.photos/seed/default/120/120'"/>
    <p>${p.name}</p>
    <span>$${parseFloat(p.price || 0).toFixed(2)}</span>
  </div>`;
}

function loadingSkeleton(n) {
  return Array(n).fill(`
    <div class="product-card" style="animation:pulse 1.5s infinite">
      <div style="aspect-ratio:1;background:#eee;border-radius:8px 8px 0 0"></div>
      <div style="padding:14px">
        <div style="height:16px;background:#eee;border-radius:4px;margin-bottom:8px"></div>
        <div style="height:12px;background:#eee;border-radius:4px;width:60%"></div>
      </div>
    </div>`).join('');
}

function showSection(id) {
  document.getElementById(id).classList.remove('hidden');
  document.getElementById(id).scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.remove('hidden');
  t.classList.add('show');
  setTimeout(() => { t.classList.remove('show'); t.classList.add('hidden'); }, 3000);
}

function escHtml(s) {
  return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

// Init
document.addEventListener('DOMContentLoaded', () => {
  loadCart();
  // Show chat badge after 3s to attract attention
  setTimeout(() => {
    document.getElementById('chatBadge').classList.remove('hidden');
  }, 3000);
});
