// Shared API and UI utilities

async function api(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);
  return data;
}

function showAlert(msg, type = 'success') {
  const area = document.getElementById('alertArea');
  const icons = { success: '✓', error: '✕', info: 'ℹ' };
  area.innerHTML = `<div class="alert alert-${type}"><span>${icons[type] || ''}</span>${msg}</div>`;
  if (type !== 'error') setTimeout(() => { area.innerHTML = ''; }, 4000);
}

function fmt(iso) {
  if (!iso) return '—';
  const d = new Date(iso + 'Z'); // treat stored UTC as UTC
  return d.toLocaleString('en-US', {
    month: 'short', day: 'numeric',
    hour: '2-digit', minute: '2-digit', hour12: true,
  });
}

function fmtTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso + 'Z');
  return d.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: true });
}

function todayISO() {
  return new Date().toISOString().slice(0, 10);
}

function pct(val, total) {
  return total ? Math.round((val / total) * 100) : 0;
}

function progressBar(booked, capacity) {
  const p = pct(booked, capacity);
  const cls = p >= 100 ? 'full' : p >= 75 ? 'high' : '';
  return `<div class="progress-bar"><div class="progress-fill ${cls}" style="width:${p}%"></div></div>`;
}
