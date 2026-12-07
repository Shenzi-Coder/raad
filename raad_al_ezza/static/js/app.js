// Mobile menu
document.addEventListener('DOMContentLoaded', () => {
  const toggle = document.getElementById('menuToggle');
  const nav = document.getElementById('mainNav');
  if (toggle && nav) toggle.addEventListener('click', () => nav.classList.toggle('open'));

  const adminToggle = document.getElementById('adminToggle');
  const adminSidebar = document.getElementById('adminSidebar');
  if (adminToggle && adminSidebar) adminToggle.addEventListener('click', () => adminSidebar.classList.toggle('open'));

  // Auto-hide flash
  setTimeout(() => document.querySelectorAll('.flash').forEach(f => f.remove()), 6000);

  // Stats counter
  document.querySelectorAll('.stat-value[data-target]').forEach(el => {
    const target = parseInt(el.dataset.target || '0', 10);
    animateCount(el, target);
  });

  // Sidebar nav active (admin)
  document.querySelectorAll('.sidebar-nav a').forEach(a => {
    a.addEventListener('click', () => {
      document.querySelectorAll('.sidebar-nav a').forEach(x => x.classList.remove('active'));
      a.classList.add('active');
    });
  });

  // Charts
  if (document.getElementById('barChart')) drawCharts();
});

function animateCount(el, target) {
  const duration = 1400;
  const start = performance.now();
  const from = 0;
  function tick(now) {
    const p = Math.min((now - start) / duration, 1);
    const eased = 1 - Math.pow(1 - p, 3);
    el.textContent = Math.floor(from + (target - from) * eased);
    if (p < 1) requestAnimationFrame(tick);
    else el.textContent = target;
  }
  requestAnimationFrame(tick);
}

function drawCharts() {
  // Bar chart
  const bar = document.getElementById('barChart');
  if (bar) {
    const ctx = bar.getContext('2d');
    const w = bar.width = bar.offsetWidth;
    const h = bar.height = 220;
    const stats = window.__STATS__ || {wins:0,peaces:0,losses:0};
    const data = [
      {label:'WINS', val:stats.wins, color:'#00E6A0'},
      {label:'PEACES', val:stats.peaces, color:'#00A8FF'},
      {label:'LOSSES', val:stats.losses, color:'#FF365D'}
    ];
    const max = Math.max(...data.map(d => d.val), 1);
    const bw = w / data.length * 0.5;
    data.forEach((d, i) => {
      const x = (i + 0.5) * (w / data.length) - bw / 2;
      const bh = (d.val / max) * (h - 40);
      const y = h - bh - 20;
      ctx.fillStyle = d.color;
      ctx.shadowColor = d.color;
      ctx.shadowBlur = 16;
      ctx.fillRect(x, y, bw, bh);
      ctx.shadowBlur = 0;
      ctx.fillStyle = '#E8EEFF';
      ctx.font = '12px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(d.label, x + bw/2, h - 4);
      ctx.fillText(String(d.val), x + bw/2, y - 6);
    });
  }
  // Pie chart
  const pie = document.getElementById('pieChart');
  if (pie) {
    const ctx = pie.getContext('2d');
    const w = pie.width = pie.offsetWidth;
    const h = pie.height = 220;
    const stats = window.__STATS__ || {wins:0,peaces:0,losses:0};
    const data = [
      {val:stats.wins, color:'#00E6A0'},
      {val:stats.peaces, color:'#00A8FF'},
      {val:stats.losses, color:'#FF365D'}
    ];
    const total = data.reduce((s,d) => s+d.val, 0) || 1;
    const cx = w/2, cy = h/2, r = Math.min(w,h)/2 - 20;
    let ang = -Math.PI/2;
    data.forEach(d => {
      const slice = (d.val / total) * Math.PI * 2;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, r, ang, ang + slice);
      ctx.closePath();
      ctx.fillStyle = d.color;
      ctx.shadowColor = d.color;
      ctx.shadowBlur = 12;
      ctx.fill();
      ctx.shadowBlur = 0;
      ang += slice;
    });
    ctx.beginPath();
    ctx.arc(cx, cy, r * 0.55, 0, Math.PI * 2);
    ctx.fillStyle = '#0B1020';
    ctx.fill();
    ctx.fillStyle = '#E8EEFF';
    ctx.font = 'bold 14px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('STATS', cx, cy + 5);
  }
}

// Live stats polling every 20s
setInterval(async () => {
  try {
    const res = await fetch('/api/stats');
    const data = await res.json();
    window.__STATS__ = {
      wins: data.wins?.value || 0,
      peaces: data.peaces?.value || 0,
      losses: data.losses?.value || 0
    };
    document.querySelectorAll('.stat-value[data-target]').forEach(el => {
      const key = el.dataset.key;
      if (data[key]) el.textContent = data[key].value;
    });
  } catch(e) {}
}, 20000);