const $ = (selector) => document.querySelector(selector);
const state = { view: "dashboard", categories: [] };

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[char]));
}

function formatCurrency(value) {
  return new Intl.NumberFormat("id-ID", {
    style: "currency", currency: "IDR", maximumFractionDigits: 0
  }).format(Number(value) || 0);
}

function formatNumber(value) {
  return new Intl.NumberFormat("id-ID").format(Number(value) || 0);
}

function formatDate(value, includeTime = true) {
  if (!value) return "—";
  const date = new Date(`${String(value).replace(" ", "T")}Z`);
  if (Number.isNaN(date.getTime())) return escapeHTML(value);
  const options = includeTime
    ? { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }
    : { day: "2-digit", month: "short", year: "numeric" };
  return new Intl.DateTimeFormat("id-ID", options).format(date);
}

async function api(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { ...(options.body ? { "Content-Type": "application/json" } : {}), ...(options.headers || {}) }
  });
  let payload = {};
  try { payload = await response.json(); } catch (_error) { /* response kosong */ }
  if (!response.ok) throw new Error(payload.error || `Permintaan gagal (${response.status}).`);
  return payload;
}

function toast(message, isError = false) {
  const region = $("#toastRegion");
  const item = document.createElement("div");
  item.className = `toast${isError ? " error" : ""}`;
  item.innerHTML = `<span class="toast-icon">${isError ? "!" : "✓"}</span><span>${escapeHTML(message)}</span>`;
  region.appendChild(item);
  window.setTimeout(() => item.remove(), 3600);
}

function setTodayDate() {
  const formatted = new Intl.DateTimeFormat("id-ID", {
    weekday: "short", day: "2-digit", month: "short", year: "numeric"
  }).format(new Date());
  $("#todayDate").textContent = formatted;
}

async function loadDashboard() {
  const response = await api("/api/dashboard");
  const data = response.data;
  $("#statProducts").textContent = formatNumber(data.total_products);
  $("#statValue").textContent = formatCurrency(data.inventory_value);
  $("#statLowStock").textContent = formatNumber(data.low_stock_count);
  $("#statCategories").textContent = formatNumber(data.category_count);
  $("#navProductCount").textContent = formatNumber(data.total_products);
  $("#lowStockBadge").textContent = formatNumber(data.low_stock_count);
  renderCategories(data.categories || []);
  renderLowStock(data.low_stock_products || []);
  renderRecentMovements(data.recent_movements || []);
}

function renderCategories(categories) {
  const target = $("#categoryBreakdown");
  const total = categories.reduce((sum, item) => sum + Number(item.product_count || 0), 0);
  $("#categoryTotalLabel").textContent = `${formatNumber(total)} SKU`;
  if (!categories.length) {
    target.innerHTML = `<div class="empty-state"><strong>Belum ada kategori</strong>Tambahkan produk untuk melihat komposisi.</div>`;
    return;
  }
  const maxValue = Math.max(...categories.map((item) => Number(item.product_count) || 0), 1);
  target.innerHTML = categories.map((item) => {
    const count = Number(item.product_count) || 0;
    const width = Math.max(4, Math.round((count / maxValue) * 100));
    return `<div class="category-row">
      <span class="category-name" title="${escapeHTML(item.category)}">${escapeHTML(item.category)}</span>
      <span class="category-track"><span class="category-fill" style="width:${width}%"></span></span>
      <span class="category-count">${formatNumber(count)}</span>
    </div>`;
  }).join("");
}

function renderLowStock(products) {
  const target = $("#lowStockList");
  if (!products.length) {
    target.innerHTML = `<div class="empty-state"><strong>Stok terkendali ✨</strong>Tidak ada produk yang perlu segera di-restock.</div>`;
    return;
  }
  target.innerHTML = products.map((product) => `
    <div class="low-stock-row">
      <span class="stock-product-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m4 7 8-4 8 4-8 4z"/><path d="M4 7v10l8 4 8-4V7M12 11v10"/></svg></span>
      <span class="stock-product-copy"><strong title="${escapeHTML(product.name)}">${escapeHTML(product.name)}</strong><small>${escapeHTML(product.sku)} · ${escapeHTML(product.category)}</small></span>
      <span class="stock-level"><strong>${formatNumber(product.stock)} ${escapeHTML(product.unit)}</strong><small>min. ${formatNumber(product.min_stock)}</small></span>
    </div>`).join("");
}

function movementType(reason) {
  const incoming = String(reason || "").toLowerCase() !== "stok keluar";
  return { incoming, label: incoming ? "Barang masuk" : "Barang keluar" };
}

function renderRecentMovements(movements) {
  const target = $("#recentMovementsBody");
  if (!movements.length) {
    target.innerHTML = `<tr><td colspan="4" class="empty-cell">Belum ada aktivitas stok.</td></tr>`;
    return;
  }
  target.innerHTML = movements.slice(0, 5).map((movement) => {
    const type = movementType(movement.reason);
    const amount = Number(movement.change_amount) || 0;
    return `<tr>
      <td><div class="activity-product"><strong>${escapeHTML(movement.product_name)}</strong><small>${escapeHTML(movement.sku)}</small></div></td>
      <td><span class="movement-tag ${type.incoming ? "" : "out"}"><i></i>${escapeHTML(movement.reason)}</span></td>
      <td class="${amount >= 0 ? "amount-in" : "amount-out"}">${amount > 0 ? "+" : ""}${formatNumber(amount)}</td>
      <td>${formatDate(movement.created_at)}</td>
    </tr>`;
  }).join("");
}

async function loadCategories() {
  const response = await api("/api/categories");
  state.categories = response.data || [];
  const select = $("#categoryFilter");
  const selected = select.value;
  select.innerHTML = `<option value="">Semua kategori</option>${state.categories.map((item) =>
    `<option value="${escapeHTML(item.category)}">${escapeHTML(item.category)}</option>`
  ).join("")}`;
  if (state.categories.some((item) => item.category === selected)) select.value = selected;
  $("#categorySuggestions").innerHTML = state.categories.map((item) =>
    `<option value="${escapeHTML(item.category)}"></option>`
  ).join("");
}

function productIcon() {
  return `<span class="product-mini-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m4 7 8-4 8 4-8 4z"/><path d="M4 7v10l8 4 8-4V7M12 11v10"/></svg></span>`;
}

function renderProducts(products) {
  const target = $("#productsTableBody");
  $("#productCount").textContent = formatNumber(products.length);
  $("#productsSummary").textContent = `${formatNumber(products.length)} produk ditampilkan`;
  if (!products.length) {
    target.innerHTML = `<tr><td colspan="6" class="empty-cell">Tidak ada produk yang cocok. Coba ubah filter atau tambahkan produk baru.</td></tr>`;
    return;
  }
  target.innerHTML = products.map((product) => {
    const low = Number(product.stock) <= Number(product.min_stock);
    return `<tr>
      <td><div class="product-cell">${productIcon()}<span class="product-cell-copy"><strong title="${escapeHTML(product.name)}">${escapeHTML(product.name)}</strong><small>${escapeHTML(product.sku)}</small></span></div></td>
      <td><span class="category-chip">${escapeHTML(product.category)}</span></td>
      <td><div class="stock-cell"><span class="stock-dot ${low ? "low" : ""}"></span><span class="stock-value">${formatNumber(product.stock)}</span><span class="stock-unit">${escapeHTML(product.unit)}</span><span class="stock-status ${low ? "low" : ""}">${low ? "Restock" : "Aman"}</span></div></td>
      <td class="price-cell">${formatCurrency(product.price)}</td>
      <td class="supplier-cell" title="${escapeHTML(product.supplier || "—")}">${escapeHTML(product.supplier || "—")}</td>
      <td><div class="action-group">
        <button class="action-button adjust" data-action="adjust" data-id="${product.id}" title="Atur stok"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>Stok</button>
        <button class="action-button" data-action="edit" data-id="${product.id}" title="Edit produk"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m14 5 5 5M4 20l4.5-1 10.8-10.8a2.1 2.1 0 0 0-3-3L5.5 16 4 20z"/></svg></button>
        <button class="action-button action-icon" data-action="delete" data-id="${product.id}" title="Hapus produk" aria-label="Hapus produk">×</button>
      </div></td>
    </tr>`;
  }).join("");
}

async function loadProducts() {
  const params = new URLSearchParams();
  const query = $("#searchInput").value.trim();
  const category = $("#categoryFilter").value;
  const stock = $("#stockFilter").value;
  if (query) params.set("q", query);
  if (category) params.set("category", category);
  if (stock && stock !== "all") params.set("stock", stock);
  const suffix = params.toString() ? `?${params.toString()}` : "";
  const response = await api(`/api/products${suffix}`);
  renderProducts(response.data || []);
}

async function loadMovements() {
  const response = await api("/api/movements?limit=300");
  const movements = response.data || [];
  const target = $("#movementsTableBody");
  $("#movementSummary").textContent = `${formatNumber(movements.length)} pergerakan stok tersimpan`;
  if (!movements.length) {
    target.innerHTML = `<tr><td colspan="5" class="empty-cell">Belum ada riwayat pergerakan.</td></tr>`;
    return;
  }
  target.innerHTML = movements.map((movement) => {
    const type = movementType(movement.reason);
    const amount = Number(movement.change_amount) || 0;
    return `<tr>
      <td><div class="movement-label">${productIcon()}<span class="movement-label-copy"><strong>${escapeHTML(movement.product_name)}</strong><small>${escapeHTML(movement.sku)}</small></span></div></td>
      <td><span class="movement-label"><span class="movement-symbol ${type.incoming ? "" : "out"}">${type.incoming ? "↙" : "↗"}</span><span class="movement-label-copy"><strong>${escapeHTML(movement.reason)}</strong><small>${type.incoming ? "Penambahan stok" : "Pengurangan stok"}</small></span></span></td>
      <td class="${amount >= 0 ? "amount-in" : "amount-out"}">${amount > 0 ? "+" : ""}${formatNumber(amount)}</td>
      <td class="movement-note" title="${escapeHTML(movement.note || "—")}">${escapeHTML(movement.note || "—")}</td>
      <td>${formatDate(movement.created_at)}</td>
    </tr>`;
  }).join("");
}

async function refreshAll() {
  await Promise.all([loadDashboard(), loadCategories(), loadProducts()]);
  if (state.view === "movements") await loadMovements();
}

function switchView(view) {
  state.view = view;
  document.querySelectorAll(".view").forEach((section) => {
    section.classList.toggle("hidden", section.id !== `view-${view}`);
  });
  document.querySelectorAll(".nav-item").forEach((button) => {
    button.classList.toggle("active", button.dataset.view === view);
  });
  const names = { dashboard: "Dashboard", products: "Produk", movements: "Riwayat stok" };
  $("#breadcrumbTitle").textContent = names[view] || "Dashboard";
  if (view === "products") loadProducts().catch((error) => toast(error.message, true));
  if (view === "movements") loadMovements().catch((error) => toast(error.message, true));
}

function openProductDialog(product = null) {
  const form = $("#productForm");
  form.reset();
  $("#productFormError").textContent = "";
  $("#productId").value = product ? product.id : "";
  $("#productDialogTitle").textContent = product ? "Edit produk" : "Tambah produk";
  $("#productDialogSubtitle").textContent = product ? "Perbarui detail katalog produk." : "Lengkapi informasi produk baru.";
  $("#saveProductButton").textContent = product ? "Simpan perubahan" : "Simpan produk";
  $("#initialStockField").hidden = Boolean(product);
  $("#productName").value = product?.name || "";
  $("#productSku").value = product?.sku || "";
  $("#productCategory").value = product?.category || "";
  $("#productSupplier").value = product?.supplier || "";
  $("#productUnit").value = product?.unit || "pcs";
  $("#productPrice").value = product?.price ?? 0;
  $("#productMinStock").value = product?.min_stock ?? 5;
  $("#productInitialStock").value = "0";
  $("#productDialog").showModal();
  window.setTimeout(() => $("#productName").focus(), 50);
}

async function openAdjustDialog(productId) {
  const response = await api(`/api/products/${productId}`);
  const product = response.data;
  $("#adjustProductId").value = product.id;
  $("#adjustProductName").textContent = `${product.name} · ${product.sku}`;
  $("#adjustCurrentStock").textContent = `${formatNumber(product.stock)} ${product.unit}`;
  $("#movementType").value = "in";
  $("#movementQuantity").value = "1";
  $("#movementNote").value = "";
  $("#adjustFormError").textContent = "";
  $("#adjustDialog").showModal();
}

function readProductForm() {
  const payload = {
    name: $("#productName").value.trim(),
    sku: $("#productSku").value.trim(),
    category: $("#productCategory").value.trim(),
    supplier: $("#productSupplier").value.trim(),
    unit: $("#productUnit").value.trim() || "pcs",
    price: Number($("#productPrice").value),
    min_stock: Number($("#productMinStock").value)
  };
  if (!$("#productId").value) payload.stock = Number($("#productInitialStock").value);
  return payload;
}

$("#productForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const id = $("#productId").value;
  const payload = readProductForm();
  const button = $("#saveProductButton");
  button.disabled = true;
  button.textContent = "Menyimpan…";
  $("#productFormError").textContent = "";
  try {
    await api(id ? `/api/products/${id}` : "/api/products", {
      method: id ? "PUT" : "POST", body: JSON.stringify(payload)
    });
    $("#productDialog").close();
    toast(id ? "Detail produk berhasil diperbarui." : "Produk baru berhasil ditambahkan.");
    await refreshAll();
  } catch (error) {
    $("#productFormError").textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = id ? "Simpan perubahan" : "Simpan produk";
  }
});

$("#adjustForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const id = $("#adjustProductId").value;
  const payload = {
    movement_type: $("#movementType").value,
    quantity: Number($("#movementQuantity").value),
    note: $("#movementNote").value.trim()
  };
  $("#adjustFormError").textContent = "";
  try {
    await api(`/api/products/${id}/adjust-stock`, { method: "POST", body: JSON.stringify(payload) });
    $("#adjustDialog").close();
    toast(payload.movement_type === "in" ? "Stok masuk berhasil dicatat." : "Stok keluar berhasil dicatat.");
    await refreshAll();
  } catch (error) {
    $("#adjustFormError").textContent = error.message;
  }
});

document.addEventListener("click", async (event) => {
  const closeButton = event.target.closest("[data-close]");
  if (closeButton) {
    document.getElementById(closeButton.dataset.close).close();
    return;
  }

  const navButton = event.target.closest("[data-view]");
  if (navButton) {
    switchView(navButton.dataset.view);
    return;
  }

  const viewLink = event.target.closest("[data-view-link]");
  if (viewLink) {
    if (viewLink.dataset.lowStock === "true") $("#stockFilter").value = "low";
    switchView(viewLink.dataset.viewLink);
    return;
  }

  const actionButton = event.target.closest("[data-action]");
  if (!actionButton) return;
  const { action, id } = actionButton.dataset;
  if (action === "add-product") {
    openProductDialog();
  } else if (action === "edit") {
    try {
      const response = await api(`/api/products/${id}`);
      openProductDialog(response.data);
    } catch (error) { toast(error.message, true); }
  } else if (action === "adjust") {
    try { await openAdjustDialog(id); } catch (error) { toast(error.message, true); }
  } else if (action === "delete") {
    const row = actionButton.closest("tr");
    const name = row?.querySelector(".product-cell-copy strong")?.textContent || "produk ini";
    if (!window.confirm(`Hapus ${name}? Riwayat stok akan tetap tersimpan.`)) return;
    try {
      const response = await api(`/api/products/${id}`, { method: "DELETE" });
      toast(response.message || "Produk berhasil dihapus.");
      await refreshAll();
    } catch (error) { toast(error.message, true); }
  }
});

let searchTimer;
$("#searchInput").addEventListener("input", () => {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(() => loadProducts().catch((error) => toast(error.message, true)), 220);
});
$("#categoryFilter").addEventListener("change", () => loadProducts().catch((error) => toast(error.message, true)));
$("#stockFilter").addEventListener("change", () => loadProducts().catch((error) => toast(error.message, true)));

setTodayDate();
refreshAll().catch((error) => toast(`Gagal memuat aplikasi: ${error.message}`, true));
