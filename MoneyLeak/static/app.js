const currency = value => new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", maximumFractionDigits: 0
}).format(value || 0);

function showStatus(message, isError = false) {
  const el = document.getElementById("status");
  el.textContent = message;
  el.className = isError ? "status error" : "status";
}

function renderRows(items) {
  const body = document.getElementById("recurringBody");
  if (!items.length) {
    body.innerHTML = '<tr><td colspan="5" class="empty">No recurring candidates detected yet.</td></tr>';
    return;
  }
  body.innerHTML = items.map(item => `
    <tr>
      <td>${escapeHtml(item.merchant)}</td>
      <td>${escapeHtml(item.frequency)}</td>
      <td>${currency(item.latest_amount)}</td>
      <td><strong>${currency(item.monthly_estimate)}</strong></td>
      <td><span class="confidence ${item.confidence === "Possible" ? "possible" : ""}">${escapeHtml(item.confidence)}</span></td>
    </tr>`).join("");
}

function renderIncreases(items) {
  const el = document.getElementById("increaseList");
  if (!items.length) {
    el.innerHTML = '<div class="empty">No possible price increases detected.</div>';
    return;
  }
  el.innerHTML = items.map(item => `
    <div class="insight-item">
      <strong>${escapeHtml(item.merchant)}</strong>
      <p>${currency(item.previous_amount)} → ${currency(item.latest_amount)}
      <span class="increase"> +${item.increase_percent}%</span></p>
    </div>`).join("");
}

function renderSmall(items) {
  const el = document.getElementById("smallList");
  if (!items.length) {
    el.innerHTML = '<div class="empty">No repeated small expenses detected.</div>';
    return;
  }
  el.innerHTML = items.map(item => `
    <div class="small-item">
      <strong>${escapeHtml(item.merchant)}</strong>
      <p>${item.payments} payments · ${currency(item.total)} total · ${currency(item.average)} average</p>
    </div>`).join("");
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  }[char]));
}

async function refreshDashboard() {
  const response = await fetch("/api/dashboard");
  if (!response.ok) throw new Error("Could not load dashboard.");
  const data = await response.json();
  document.getElementById("monthlyTotal").textContent = currency(data.monthly_recurring_total);
  document.getElementById("annualTotal").textContent = currency(data.potential_annual_total);
  document.getElementById("recurringCount").textContent = data.recurring.length;
  document.getElementById("transactionCount").textContent = data.transactions;
  document.getElementById("recurringPill").textContent = `${data.recurring.length} found`;
  renderRows(data.recurring);
  renderIncreases(data.price_increases);
  renderSmall(data.small_repeats);
}

document.getElementById("uploadForm").addEventListener("submit", async event => {
  event.preventDefault();
  const file = document.getElementById("csvFile").files[0];
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  showStatus("Analyzing transactions…");
  try {
    const response = await fetch("/api/upload", { method: "POST", body: form });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Upload failed.");
    await refreshDashboard();
    let message = `Successfully imported ${result.imported} transactions.`;

    if (result.duplicates_removed > 0) {
    message += ` ${result.duplicates_removed} duplicate transaction(s) removed.`;
}

    showStatus(message);
    } catch (error) {
    showStatus(error.message, true);
  }
});

document.getElementById("demoBtn").addEventListener("click", async () => {
  showStatus("Loading sample transactions…");
  try {
    const response = await fetch("/api/demo", { method: "POST" });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not load demo data.");
    await refreshDashboard();
    showStatus(`Demo loaded: ${result.imported} transactions. Try uploading your own CSV next.`);
  } catch (error) {
    showStatus(error.message, true);
  }
});

refreshDashboard().catch(error => showStatus(error.message, true));
