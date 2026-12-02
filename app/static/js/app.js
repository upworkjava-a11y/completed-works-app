function fmtNum(n) {
  return Number(n || 0).toLocaleString("ru-RU").replace(/,/g, " ");
}

function showToast(msg) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.querySelector("span").textContent = msg;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 1800);
  if (window.lucide) lucide.createIcons();
}

async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (res.status === 401) {
    window.location.href = "/admin/login";
    throw new Error("Unauthorized");
  }
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

function toggleChildren(productId) {
  document.querySelectorAll(`[data-parent="${productId}"]`).forEach((row) => {
    row.style.display = row.style.display === "none" ? "" : "none";
  });
  const btn = document.querySelector(`[data-expand="${productId}"]`);
  if (btn) btn.classList.toggle("open");
}

async function saveDetailCount(input) {
  const id = input.dataset.id;
  const count = parseInt(input.value.replace(/\s/g, ""), 10);
  if (Number.isNaN(count) || count < 0) {
    showToast("Invalid number");
    return;
  }
  input.disabled = true;
  try {
    await api(`/api/details/${id}/count`, {
      method: "POST",
      body: JSON.stringify({ count }),
    });
    const meta = document.getElementById("adminMeta");
    showToast((meta && meta.dataset.saved) || "Saved");
    // soft reload to refresh parent totals / mismatch
    setTimeout(() => window.location.reload(), 350);
  } catch (e) {
    showToast(e.message);
  } finally {
    input.disabled = false;
  }
}

async function addDetail(periodId, productId) {
  const name = prompt("Category name:");
  if (!name) return;
  const countStr = prompt("Count:", "0");
  const count = parseInt(countStr || "0", 10);
  await api("/api/details", {
    method: "POST",
    body: JSON.stringify({
      period_id: periodId,
      product_id: productId,
      category_name: name,
      count,
    }),
  });
  showToast("OK");
  window.location.reload();
}

async function deleteDetail(id) {
  const meta = document.getElementById("adminMeta");
  if (!confirm((meta && meta.dataset.confirmDelete) || "Delete?")) return;
  await api(`/api/details/${id}`, { method: "DELETE" });
  showToast("OK");
  window.location.reload();
}

async function addProduct(periodId) {
  const name = prompt("Product name (EN):");
  if (!name) return;
  await api("/api/products", {
    method: "POST",
    body: JSON.stringify({
      period_id: periodId,
      name_en: name,
      name_uz: name,
      name_ru: name,
    }),
  });
  window.location.reload();
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("input.cell-input").forEach((input) => {
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        saveDetailCount(input);
      }
    });
    input.addEventListener("blur", () => {
      if (input.dataset.dirty === "1") saveDetailCount(input);
    });
    input.addEventListener("input", () => {
      input.dataset.dirty = "1";
    });
  });
});
