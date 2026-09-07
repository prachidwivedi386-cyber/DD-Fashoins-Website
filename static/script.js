const state = {
  products: [],
  cart: [],
  activeFilter: document.body.dataset.category || 'All',
};

const productGrid = document.getElementById('productGrid');
const cartItems = document.getElementById('cartItems');
const subtotalValue = document.getElementById('subtotalValue');
const cartCount = document.getElementById('cartCount');
const cartPanel = document.getElementById('cartPanel');
const checkoutModal = document.getElementById('checkoutModal');
const checkoutTotal = document.getElementById('checkoutTotal');
const toast = document.getElementById('toast');

const isStorePage = productGrid && cartItems && cartPanel && checkoutModal;

// A real clothing photo is safer than a generic illustration if an image is
// ever unavailable.
const fallbackImage = '/static/women-catalog.jpg';

const money = (value) => `₹${Number(value).toLocaleString('en-IN')}`;

async function fetchProducts() {
  const category = document.body.dataset.category;
  const endpoint = category ? `/api/products?category=${encodeURIComponent(category)}` : '/api/products';
  const response = await fetch(endpoint);
  const products = await response.json();
  state.products = products;
  renderProducts();
}

function renderProducts() {
  const filtered = state.activeFilter === 'All'
    ? state.products
    : state.products.filter((product) => product.category === state.activeFilter);

  productGrid.innerHTML = filtered.map((product) => `
    <article class="product-card" data-id="${product.id}">
      <div class="product-image">
        <span class="product-badge">New</span>
        <button class="wish-button" type="button" aria-label="Save ${product.name}">♡</button>
        <img src="${product.image_url}" alt="${product.name}" onerror="this.onerror=null;this.src='${fallbackImage}';" />
      </div>
      <div class="product-info">
        <h3>${product.name}</h3>
        <p class="product-description">${product.description}</p>
        <div class="product-rating"><span>4.${(product.id % 5) + 3} ★</span><small>${product.stock + 14} ratings</small></div>
        <div class="product-footer">
          <span class="price">${money(product.price)} <del>${money(Math.round(product.price * 1.35))}</del> <em>${25 + (product.id % 20)}% OFF</em></span>
          <button class="add-btn" data-product-id="${product.id}">Add to cart</button>
        </div>
      </div>
    </article>
  `).join('');

  document.querySelectorAll('.add-btn').forEach((button) => {
    button.addEventListener('click', () => addToCart(Number(button.dataset.productId)));
  });
}

function addToCart(productId) {
  const product = state.products.find((item) => item.id === productId);
  if (!product) return;

  const existingItem = state.cart.find((item) => item.id === productId);
  if (existingItem) {
    existingItem.quantity += 1;
  } else {
    state.cart.push({ ...product, quantity: 1 });
  }

  renderCart();
  showToast(`${product.name} added to cart`);
}

function updateQuantity(productId, change) {
  const item = state.cart.find((entry) => entry.id === productId);
  if (!item) return;

  item.quantity += change;
  if (item.quantity <= 0) {
    state.cart = state.cart.filter((entry) => entry.id !== productId);
  }

  renderCart();
}

function renderCart() {
  if (!state.cart.length) {
    cartItems.innerHTML = '<p class="empty-cart">Your cart is empty. Add a few essentials to continue.</p>';
    subtotalValue.textContent = money(0);
    cartCount.textContent = 0;
    checkoutTotal.textContent = 'Total: ' + money(0);
    return;
  }

  cartItems.innerHTML = state.cart.map((item) => `
    <div class="cart-item">
      <img src="${item.image_url}" alt="${item.name}" onerror="this.onerror=null;this.src='${fallbackImage}';" />
      <div>
        <h4>${item.name}</h4>
        <div class="item-meta">${item.category}</div>
        <div class="quantity-control">
          <button data-action="decrease" data-id="${item.id}">-</button>
          <span>${item.quantity}</span>
          <button data-action="increase" data-id="${item.id}">+</button>
        </div>
      </div>
      <div class="item-price">${money(item.price * item.quantity)}</div>
    </div>
  `).join('');

  document.querySelectorAll('[data-action]').forEach((button) => {
    button.addEventListener('click', () => {
      const id = Number(button.dataset.id);
      const action = button.dataset.action;
      updateQuantity(id, action === 'increase' ? 1 : -1);
    });
  });

  const subtotal = state.cart.reduce((sum, item) => sum + item.price * item.quantity, 0);
  subtotalValue.textContent = money(subtotal);
  checkoutTotal.textContent = 'Total: ' + money(subtotal);
  cartCount.textContent = state.cart.reduce((total, item) => total + item.quantity, 0);
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.remove('hidden');
  clearTimeout(showToast.timeoutId);
  showToast.timeoutId = setTimeout(() => toast.classList.add('hidden'), 2200);
}

function openCart() {
  cartPanel.classList.add('open');
}

function closeCart() {
  cartPanel.classList.remove('open');
}

function openCheckout() {
  if (!state.cart.length) {
    showToast('Add items to your cart first');
    return;
  }
  closeCart();
  checkoutModal.classList.remove('hidden');
}

function closeCheckout() {
  checkoutModal.classList.add('hidden');
}

async function submitCheckout(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const formData = new FormData(form);

  const deliveryDate = formData.get('delivery_date');
  const payload = {
    customer: {
      name: formData.get('name'),
      email: formData.get('email'),
      phone: formData.get('phone'),
      address: formData.get('address'),
      city: formData.get('city'),
      postcode: formData.get('postcode'),
    },
    delivery_date: deliveryDate,
    cart: state.cart.map((item) => ({
      id: item.id,
      quantity: item.quantity,
    })),
  };

  const response = await fetch('/api/checkout', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  const result = await response.json();
  if (!response.ok) {
    showToast(result.message || 'Unable to process order');
    return;
  }

  showToast(`Order placed successfully. #${result.order_id}`);
  state.cart = [];
  renderCart();
  form.reset();
  closeCheckout();
}

if (isStorePage) {
  const cartButton = document.getElementById('cartButton');
  if (cartButton) cartButton.addEventListener('click', openCart);
  document.getElementById('closeCart').addEventListener('click', closeCart);
  document.getElementById('checkoutButton').addEventListener('click', openCheckout);
  document.getElementById('closeCheckout').addEventListener('click', closeCheckout);
  document.getElementById('checkoutForm').addEventListener('submit', submitCheckout);
}

document.querySelectorAll('.pill').forEach((button) => {
  button.addEventListener('click', () => {
    state.activeFilter = button.dataset.filter;
    document.querySelectorAll('.pill').forEach((pill) => pill.classList.toggle('active', pill === button));
    renderProducts();
  });
});

fetchProducts();
renderCart();
