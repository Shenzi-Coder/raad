/* ═══════════════════════════════════════════════════════════════
   RAAD AL-EZZA — Hacker UI JavaScript
   ═══════════════════════════════════════════════════════════════ */

document.addEventListener('DOMContentLoaded', () => {
  initMenu();
  initAdminMenu();
  initFlash();
  initCounters();
  initSidebarNav();
  initCharts();
  initGlitch();
  initMatrixRain();
  initPolling();
});

/* ═══ Mobile menu ═══ */
function initMenu() {
  const toggle = document.getElementById('menuToggle');
  const nav = document.getElementById('mainNav');
  if (toggle && nav) {
    toggle.addEventListener('click', () => nav.classList.toggle('open'));
  }
}

function initAdminMenu() {
  const adminToggle = document.getElementById('adminToggle');
  const adminSidebar = document.getElementById('adminSidebar');
  if (adminToggle && adminSidebar) {
    adminToggle.addEventListener('click', () => adminSidebar.classList.toggle('open'));
  }
}

/* ═══ Flash auto-dismiss ═══ */
function initFlash() {
  setTimeout(() => {
    document.querySelectorAll('.flash').forEach(f => {
      f.style.transition = 'opacity .5s, transform .5s';
      f.style.opacity = '0';
      f.style.transform = 'translateY(-10px)';
      setTimeout(() => f.remove(), 500);
    });
  }, 6000);
}

/* ═══ Animated counters ═══ */
function initCounters() {
  document.querySelectorAll('.stat-value[data-target]').forEach(el => {
    animateCount(el, parseInt(el.dataset.target || '0', 10));
  });
}

function animateCount(el, target) {
  const duration = 1400;
  const start = performance.now();
  function tick(now) {
    const p = Math.min((now - start) / duration, 1);
    const eased = 1 - Math.pow(1 - p, 3);
    el.textContent = Math.floor(target * eased);
    if (p < 1) requestAnimationFrame(tick);
    else el.textContent = target;
  }
  requestAnimationFrame(tick);
}

/* ═══ Sidebar active link ═══ */
function initSidebarNav() {
  document.querySelectorAll('.sidebar-nav a').forEach(a => {
    a.addEventListener('click', () => {
      document.querySelectorAll('.sidebar-nav a').forEach(x => x.classList.remove('active'));
      a.classList.add('active');
    });
  });
}

/* ═══ Charts ═══ */
function initCharts() {
  if (document.getElementById('barChart') || document.getElementById('pieChart')) {
    // Parse stats from DOM
    window.__STATS__ = window.__STATS__ || {};
    document.querySelectorAll('.stat-value[data-key]').forEach(el => {
      window.__STATS__[el.dataset.key] = { value: parseInt(el.dataset.target || '0', 10) };
    });
    drawCharts();
    window.addEventListener('resize', debounce(drawCharts, 200));
  }
}

function drawCharts() {
  const stats = window.__STATS__ || {};
  const w = (stats.wins && stats.wins.value) || 0;
  const p = (stats.peaces && stats.peaces.value) || 0;
  const l = (stats.losses && stats.losses.value) || 0;

  drawBarChart(w, p, l);
  drawPieChart(w, p, l);
}

function drawBarChart(w, p, l) {
  const canvas = document.getElementById('barChart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const W = canvas.offsetWidth;
  const H = 220;
  canvas.width = W * dpr;
  canvas.height = H * dpr;
  canvas.style.height = H + 'px';
  ctx.scale(dpr, dpr);

  ctx.clearRect(0, 0, W, H);

  const data = [
    { label: 'WINS', val: w, color: '#00ff41' },
    { label: 'PEACES', val: p, color: '#00a8ff' },
    { label: 'LOSSES', val: l, color: '#ff365d' }
  ];
  const max = Math.max(w, p, l, 1);
  const bw = W / data.length * 0.5;

  data.forEach((d, i) => {
    const x = (i + 0.5) * (W / data.length) - bw / 2;
    const bh = (d.val / max) * (H - 50);
    const y = H - bh - 25;

    // glow bar
    ctx.fillStyle = d.color;
    ctx.shadowColor = d.color;
    ctx.shadowBlur = 18;
    ctx.fillRect(x, y, bw, bh);
    ctx.shadowBlur = 0;

    // grid line
    ctx.strokeStyle = 'rgba(0,255,65,0.08)';
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(W, y);
    ctx.stroke();

    // label
    ctx.fillStyle = '#d4f4dd';
    ctx.font = '11px "Courier New",monospace';
    ctx.textAlign = 'center';
    ctx.fillText(d.label, x + bw / 2, H - 6);
    ctx.fillStyle = d.color;
    ctx.font = 'bold 13px "Courier New",monospace';
    ctx.fillText(String(d.val), x + bw / 2, y - 6);
  });
}

function drawPieChart(w, p, l) {
  const canvas = document.getElementById('pieChart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const W = canvas.offsetWidth;
  const H = 220;
  canvas.width = W * dpr;
  canvas.height = H * dpr;
  canvas.style.height = H + 'px';
  ctx.scale(dpr, dpr);

  ctx.clearRect(0, 0, W, H);

  const data = [
    { val: w, color: '#00ff41' },
    { val: p, color: '#00a8ff' },
    { val: l, color: '#ff365d' }
  ];
  const total = w + p + l || 1;
  const cx = W / 2, cy = H / 2, r = Math.min(W, H) / 2 - 20;
  let ang = -Math.PI / 2;

  data.forEach(d => {
    const slice = (d.val / total) * Math.PI * 2;
    if (slice === 0) return;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, r, ang, ang + slice);
    ctx.closePath();
    ctx.fillStyle = d.color;
    ctx.shadowColor = d.color;
    ctx.shadowBlur = 14;
    ctx.fill();
    ctx.shadowBlur = 0;
    ang += slice;
  });

  // center hole
  ctx.beginPath();
  ctx.arc(cx, cy, r * 0.55, 0, Math.PI * 2);
  ctx.fillStyle = '#05070d';
  ctx.fill();

  ctx.fillStyle = '#00ff41';
  ctx.font = 'bold 12px "Courier New",monospace';
  ctx.textAlign = 'center';
  ctx.fillText('STATS', cx, cy + 4);
}

/* ═══ Glitch on hero title ═══ */
function initGlitch() {
  const el = document.querySelector('.hero-title');
  if (!el || el.dataset.glitch) return;
  el.dataset.glitch = '1';

  setInterval(() => {
    if (Math.random() > 0.75) {
      el.style.filter = 'hue-rotate(' + (Math.random() * 80 - 40) + 'deg)';
      setTimeout(() => { el.style.filter = ''; }, 150);
    }
  }, 3000);
}

/* ═══ Matrix rain on hero (subtle) ═══ */
function initMatrixRain() {
  const hero = document.querySelector('.hero');
  if (!hero) return;

  const canvas = document.createElement('canvas');
  canvas.style.cssText = 'position:absolute;inset:0;pointer-events:none;opacity:0.15;z-index:0';
  hero.appendChild(canvas);

  const ctx = canvas.getContext('2d');
  const chars = 'アイウエオカキクケコサシスセソタチツテト01RAAD EZZA 01';
  let cols, drops, fontSize = 14;

  function resize() {
    canvas.width = hero.offsetWidth;
    canvas.height = hero.offsetHeight;
    cols = Math.floor(canvas.width / fontSize);
    drops = Array(cols).fill(0).map(() => Math.random() * -50);
  }

  resize();
  window.addEventListener('resize', debounce(resize, 300));

  function draw() {
    ctx.fillStyle = 'rgba(5,7,13,0.06)';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = '#00ff41';
    ctx.font = fontSize + 'px "Courier New",monospace';
    for (let i = 0; i < drops.length; i++) {
      const text = chars[Math.floor(Math.random() * chars.length)];
      ctx.fillText(text, i * fontSize, drops[i] * fontSize);
      if (drops[i] * fontSize > canvas.height && Math.random() > 0.975) {
        drops[i] = 0;
      }
      drops[i]++;
    }
  }

  let raf;
  let last = 0;
  function loop(ts) {
    if (ts - last > 80) { draw(); last = ts; }
    raf = requestAnimationFrame(loop);
  }
  raf = requestAnimationFrame(loop);
}

/* ═══ Polling stats every 20s ═══ */
function initPolling() {
  if (!document.querySelector('.stat-value[data-target]')) return;

  setInterval(async () => {
    try {
      const res = await fetch('/api/stats');
      const data = await res.json();
      window.__STATS__ = data;
      document.querySelectorAll('.stat-value[data-target]').forEach(el => {
        const key = el.dataset.key;
        if (data[key]) el.textContent = data[key].value;
      });
      drawCharts();
    } catch (e) { /* silent */ }
  }, 20000);
}

/* ═══ Debounce helper ═══ */
function debounce(fn, delay) {
  let t;
  return function (...args) {
    clearTimeout(t);
    t = setTimeout(() => fn.apply(this, args), delay);
  };
}

/* ═══ Terminal typing effect on login page ═══ */
(function () {
  const loginSub = document.querySelector('.login-sub');
  if (loginSub && !loginSub.dataset.typed) {
    loginSub.dataset.typed = '1';
    const original = loginSub.textContent;
    loginSub.textContent = '';
    let i = 0;
    const timer = setInterval(() => {
      if (i >= original.length) { clearInterval(timer); return; }
      loginSub.textContent += original[i++];
    }, 40);
  }
})();
