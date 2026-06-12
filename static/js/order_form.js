// Shared JS for new order + edit order forms

let selectedCustomerId = null;
let itemCount = 0;

// ===== Customer Search (new order only) =====
const searchInput = document.getElementById('customerSearch');
const dropdown = document.getElementById('customerDropdown');
const selectedBadge = document.getElementById('customerSelectedBadge');

if (searchInput) {
  let debounceTimer;
  searchInput.addEventListener('input', function () {
    clearTimeout(debounceTimer);
    const q = this.value.trim();
    if (!q) { hideDropdown(); return; }
    debounceTimer = setTimeout(() => fetchCustomers(q), 250);
  });

  document.addEventListener('click', function (e) {
    if (!e.target.closest('#customerSearch') && !e.target.closest('#customerDropdown')) {
      hideDropdown();
    }
  });

  document.getElementById('clearCustomer') && document.getElementById('clearCustomer').addEventListener('click', function () {
    selectedCustomerId = null;
    selectedBadge.classList.add('d-none');
    searchInput.value = '';
    enableCustomerFields(true);
  });
}

async function fetchCustomers(q) {
  const res = await fetch(`/api/customers/search?q=${encodeURIComponent(q)}`);
  const data = await res.json();
  renderDropdown(data);
}

function renderDropdown(items) {
  if (!dropdown) return;
  if (!items.length) { hideDropdown(); return; }
  dropdown.innerHTML = items.map(c => `
    <div class="dropdown-item-custom" data-id="${c.id}" data-name="${escHtml(c.name)}"
         data-phone="${escHtml(c.phone)}" data-address="${escHtml(c.address)}" data-note="${escHtml(c.note||'')}">
      <div class="name">${escHtml(c.name)} <span class="text-muted fw-normal">— ${escHtml(c.phone)}</span></div>
      <div class="sub">${c.address ? escHtml(c.address) : '<em>Chưa có địa chỉ</em>'}</div>
    </div>
  `).join('');
  dropdown.classList.add('show');

  dropdown.querySelectorAll('.dropdown-item-custom').forEach(el => {
    el.addEventListener('click', function () {
      selectCustomer(this.dataset);
    });
  });
}

function selectCustomer(d) {
  selectedCustomerId = d.id;
  document.getElementById('selectedCustomerName').textContent = `${d.name} — ${d.phone}`;
  selectedBadge && selectedBadge.classList.remove('d-none');
  searchInput.value = '';
  hideDropdown();

  // Fill in fields
  setValue('customerName', d.name);
  setValue('customerPhone', d.phone);
  setValue('customerAddress', d.address);
  setValue('customerNote', d.note || '');
  enableCustomerFields(false);
}

function enableCustomerFields(enable) {
  ['customerName','customerPhone'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.disabled = !enable;
  });
}

function hideDropdown() {
  dropdown && dropdown.classList.remove('show');
}

function setValue(id, val) {
  const el = document.getElementById(id);
  if (el) el.value = val;
}

function escHtml(str) {
  return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

// ===== Item Management =====
const itemsList = document.getElementById('itemsList');
const emptyItems = document.getElementById('emptyItems');
const template = document.getElementById('itemTemplate');
const totalAmountEl = document.getElementById('totalAmount');

document.getElementById('addItemBtn') && document.getElementById('addItemBtn').addEventListener('click', addItem);

function addItem(data = {}) {
  const clone = template.content.cloneNode(true);
  const row = clone.querySelector('.item-row');
  row.dataset.idx = itemCount++;

  if (data.product_name) row.querySelector('.item-name').value = data.product_name;
  if (data.size) row.querySelector('.item-size').value = data.size;
  if (data.color) row.querySelector('.item-color').value = data.color;
  if (data.price) row.querySelector('.item-price').value = data.price;
  if (data.quantity) row.querySelector('.item-qty').value = data.quantity;

  row.querySelector('.remove-item-btn').addEventListener('click', function () {
    row.remove();
    updateTotal();
    toggleEmpty();
  });

  row.querySelectorAll('.item-price, .item-qty').forEach(el => {
    el.addEventListener('input', () => updateRowSubtotal(row));
  });

  itemsList.appendChild(clone);
  updateRowSubtotal(row);
  toggleEmpty();
}

function updateRowSubtotal(row) {
  const price = parseFloat(row.querySelector('.item-price').value) || 0;
  const qty = parseInt(row.querySelector('.item-qty').value) || 0;
  row.querySelector('.item-subtotal').textContent = formatVND(price * qty);
  updateTotal();
}

function updateTotal() {
  let total = 0;
  itemsList.querySelectorAll('.item-row').forEach(row => {
    const price = parseFloat(row.querySelector('.item-price').value) || 0;
    const qty = parseInt(row.querySelector('.item-qty').value) || 0;
    total += price * qty;
  });
  if (totalAmountEl) totalAmountEl.textContent = formatVND(total);
}

function toggleEmpty() {
  if (!emptyItems) return;
  const hasItems = itemsList.querySelectorAll('.item-row').length > 0;
  emptyItems.classList.toggle('d-none', hasItems);
}

function formatVND(n) {
  return new Intl.NumberFormat('vi-VN').format(Math.round(n)) + 'đ';
}

// ===== Load existing items (edit mode) =====
if (typeof EXISTING_ITEMS !== 'undefined' && EXISTING_ITEMS.length) {
  EXISTING_ITEMS.forEach(item => addItem(item));
}

// ===== Save Order =====
document.getElementById('saveOrderBtn') && document.getElementById('saveOrderBtn').addEventListener('click', async function () {
  const btn = this;
  const orderDate = document.getElementById('orderDate').value;
  if (!orderDate) { alert('Vui lòng chọn ngày đặt hàng!'); return; }

  // Validate customer
  const custName = document.getElementById('customerName');
  const custPhone = document.getElementById('customerPhone');
  const custId = document.getElementById('customerIdHidden');

  const effectiveCustId = selectedCustomerId || (custId ? custId.value : null);

  if (!effectiveCustId) {
    if (!custName || !custName.value.trim()) { alert('Vui lòng nhập tên khách hàng!'); return; }
    if (!custPhone || !custPhone.value.trim()) { alert('Vui lòng nhập SĐT khách hàng!'); return; }
  }

  // Collect items
  const items = [];
  let valid = true;
  itemsList.querySelectorAll('.item-row').forEach(row => {
    const name = row.querySelector('.item-name').value.trim();
    if (!name) { valid = false; return; }
    items.push({
      product_name: name,
      size: row.querySelector('.item-size').value.trim(),
      color: row.querySelector('.item-color').value.trim(),
      price: parseFloat(row.querySelector('.item-price').value) || 0,
      quantity: parseInt(row.querySelector('.item-qty').value) || 1,
    });
  });

  if (!valid) { alert('Vui lòng nhập tên cho tất cả sản phẩm!'); return; }
  if (!items.length) { alert('Vui lòng thêm ít nhất một sản phẩm!'); return; }

  const payload = {
    customer_id: effectiveCustId || null,
    customer_name: custName ? custName.value.trim() : '',
    customer_phone: custPhone ? custPhone.value.trim() : '',
    customer_address: document.getElementById('customerAddress') ? document.getElementById('customerAddress').value : '',
    customer_note: document.getElementById('customerNote') ? document.getElementById('customerNote').value : '',
    order_date: orderDate,
    status: document.getElementById('orderStatus').value,
    note: document.getElementById('orderNote').value,
    items,
  };

  btn.disabled = true;
  btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Đang lưu...';

  try {
    const res = await fetch(SAVE_URL, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (data.success) {
      window.location.href = REDIRECT_URL;
    } else {
      alert('Có lỗi xảy ra, vui lòng thử lại!');
      btn.disabled = false;
      btn.innerHTML = '<i class="bi bi-save-fill me-2"></i>Lưu đơn hàng';
    }
  } catch (e) {
    alert('Lỗi kết nối, vui lòng thử lại!');
    btn.disabled = false;
    btn.innerHTML = '<i class="bi bi-save-fill me-2"></i>Lưu đơn hàng';
  }
});
