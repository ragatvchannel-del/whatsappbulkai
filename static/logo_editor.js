/* Logo editor: crop, remove background (edge flood-fill with feathered, de-fringed edges), trim. No network. */
window.LogoEditor = function (opts) {
  const $ = id => document.getElementById(id);
  const view = $(opts.canvas), vctx = view.getContext('2d');
  let cur = null, orig = null, hist = [], cropMode = false, sel = null, drag = null;
  const MAX = 700;

  const clone = c => { const n = document.createElement('canvas'); n.width = c.width; n.height = c.height; n.getContext('2d').drawImage(c, 0, 0); return n; };
  const status = t => { if (opts.status) $(opts.status).textContent = t; };
  const enable = on => (opts.tools || []).forEach(id => { const b = $(id); if (b) b.disabled = !on; });

  function draw() {
    if (!cur) { view.width = 300; view.height = 160; vctx.clearRect(0, 0, 300, 160); return; }
    view.width = cur.width; view.height = cur.height;
    vctx.clearRect(0, 0, view.width, view.height);
    vctx.drawImage(cur, 0, 0);
    if (cropMode && sel) {
      const { x, y, w, h } = norm(sel);
      vctx.fillStyle = 'rgba(0,0,0,.45)';
      vctx.fillRect(0, 0, view.width, y); vctx.fillRect(0, y + h, view.width, view.height - y - h);
      vctx.fillRect(0, y, x, h); vctx.fillRect(x + w, y, view.width - x - w, h);
      vctx.setLineDash([8, 6]); vctx.lineWidth = Math.max(2, view.width / 250); vctx.strokeStyle = '#ffd34d';
      vctx.strokeRect(x, y, w, h); vctx.setLineDash([]);
    }
  }
  const norm = s => ({ x: Math.round(Math.min(s.x0, s.x1)), y: Math.round(Math.min(s.y0, s.y1)),
                       w: Math.round(Math.abs(s.x1 - s.x0)), h: Math.round(Math.abs(s.y1 - s.y0)) });
  const pos = e => { const r = view.getBoundingClientRect();
    return { x: Math.max(0, Math.min(view.width, (e.clientX - r.left) * view.width / r.width)),
             y: Math.max(0, Math.min(view.height, (e.clientY - r.top) * view.height / r.height)) }; };
  function push() { hist.push(clone(cur)); if (hist.length > 15) hist.shift(); }
  function changed() { draw(); if (opts.onChange) opts.onChange(); }

  view.addEventListener('pointerdown', e => { if (!cropMode || !cur) return; const p = pos(e); drag = true;
    sel = { x0: p.x, y0: p.y, x1: p.x, y1: p.y }; view.setPointerCapture(e.pointerId); draw(); });
  view.addEventListener('pointermove', e => { if (!drag) return; const p = pos(e); sel.x1 = p.x; sel.y1 = p.y; draw(); });
  view.addEventListener('pointerup', () => { drag = false; });

  function load(file) {
    if (!file) return;
    if (!/^image\/(png|jpeg|webp|gif)$/.test(file.type)) { status('PNG / JPG / WEBP image மட்டும்'); return; }
    const url = URL.createObjectURL(file), img = new Image();
    img.onload = () => {
      const s = Math.min(1, MAX / Math.max(img.width, img.height));
      const c = document.createElement('canvas'); c.width = Math.round(img.width * s); c.height = Math.round(img.height * s);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      cur = c; orig = clone(c); hist = []; cropMode = false; sel = null;
      URL.revokeObjectURL(url); enable(true); status('Logo ரெடி. Crop / Background நீக்கு பயன்படுத்தலாம்.'); changed();
    };
    img.onerror = () => status('இந்த image-ஐ திறக்க முடியல');
    img.src = url;
  }

  function toggleCrop() {
    if (!cur) return;
    if (!cropMode) { cropMode = true; sel = { x0: cur.width * .08, y0: cur.height * .08, x1: cur.width * .92, y1: cur.height * .92 };
      status('Logo மேல வேண்டிய பகுதியை இழுத்து select பண்ணுங்க, அப்புறம் "Crop apply" அழுத்துங்க.'); draw(); return true; }
    const { x, y, w, h } = norm(sel); cropMode = false; sel = null;
    if (w < 8 || h < 8) { status('Crop பகுதி ரொம்ப சின்னது'); draw(); return false; }
    push(); const c = document.createElement('canvas'); c.width = w; c.height = h;
    c.getContext('2d').drawImage(cur, x, y, w, h, 0, 0, w, h); cur = c; status('Crop ஆச்சு'); changed(); return false;
  }
  const cropping = () => cropMode;

  function removeBg(tol, smooth) {
    if (!cur) return;
    const w = cur.width, h = cur.height, ctx = cur.getContext('2d');
    const id = ctx.getImageData(0, 0, w, h), d = id.data;
    const counts = new Map(), edges = [];
    for (let x = 0; x < w; x++) edges.push(x, x + (h - 1) * w);
    for (let y = 1; y < h - 1; y++) edges.push(y * w, y * w + w - 1);
    for (const p of edges) { const i = p * 4; if (d[i + 3] < 128) continue;
      const k = (d[i] >> 4) << 8 | (d[i + 1] >> 4) << 4 | (d[i + 2] >> 4); counts.set(k, (counts.get(k) || 0) + 1); }
    if (!counts.size) { status('Background ஏற்கனவே transparent-ஆ இருக்கு'); return; }
    let best = 0, bk = 0; counts.forEach((v, k) => { if (v > best) { best = v; bk = k; } });
    let br = 0, bg = 0, bb = 0, n = 0;
    for (const p of edges) { const i = p * 4; const k = (d[i] >> 4) << 8 | (d[i + 1] >> 4) << 4 | (d[i + 2] >> 4);
      if (k === bk && d[i + 3] >= 128) { br += d[i]; bg += d[i + 1]; bb += d[i + 2]; n++; } }
    br /= n; bg /= n; bb /= n;
    const dist = i => Math.sqrt((d[i] - br) ** 2 + (d[i + 1] - bg) ** 2 + (d[i + 2] - bb) ** 2);
    push();
    const mask = new Uint8Array(w * h), stack = [];
    for (const p of edges) if (d[p * 4 + 3] < 16 || dist(p * 4) < tol) stack.push(p);
    while (stack.length) {
      const p = stack.pop(); if (mask[p]) continue;
      const i = p * 4; if (!(d[i + 3] < 16 || dist(i) < tol)) continue;
      mask[p] = 1; const x = p % w;
      if (x > 0 && !mask[p - 1]) stack.push(p - 1); if (x < w - 1 && !mask[p + 1]) stack.push(p + 1);
      if (p >= w && !mask[p - w]) stack.push(p - w); if (p < w * (h - 1) && !mask[p + w]) stack.push(p + w);
    }
    const soft = tol * (0.6 + smooth * 0.35);
    const alpha = new Float32Array(w * h);
    for (let p = 0; p < w * h; p++) alpha[p] = mask[p] ? 0 : d[p * 4 + 3] / 255;
    for (let p = 0; p < w * h; p++) {                         // feather pixels touching the background
      if (mask[p]) continue; const x = p % w;
      const near = (x > 0 && mask[p - 1]) || (x < w - 1 && mask[p + 1]) || (p >= w && mask[p - w]) || (p < w * (h - 1) && mask[p + w]);
      if (!near) continue; const t = Math.min(1, Math.max(0, (dist(p * 4) - tol) / soft));
      alpha[p] = Math.min(alpha[p], 0.15 + 0.85 * t);
    }
    for (let pass = 0; pass < smooth; pass++) {               // soften the alpha edge only
      const a2 = alpha.slice();
      for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
        const p = y * w + x, v = alpha[p];
        const nb = alpha[p - 1] + alpha[p + 1] + alpha[p - w] + alpha[p + w];
        if (v > 0.98 && nb > 3.9) continue; if (v < 0.02 && nb < 0.1) continue;
        a2[p] = (v * 4 + nb + (alpha[p - w - 1] + alpha[p - w + 1] + alpha[p + w - 1] + alpha[p + w + 1]) * 0.5) / 10;
      }
      alpha.set(a2);
    }
    for (let p = 0; p < w * h; p++) {
      const i = p * 4, a = alpha[p];
      if (a <= 0.01) { d[i + 3] = 0; continue; }
      if (a < 0.99) {                                         // remove background colour fringe
        d[i] = Math.max(0, Math.min(255, (d[i] - br * (1 - a)) / a));
        d[i + 1] = Math.max(0, Math.min(255, (d[i + 1] - bg * (1 - a)) / a));
        d[i + 2] = Math.max(0, Math.min(255, (d[i + 2] - bb * (1 - a)) / a));
      }
      d[i + 3] = Math.round(a * 255);
    }
    ctx.putImageData(id, 0, 0);
    trim(true);
    status('Background நீக்கியாச்சு. சரியா வரலைன்னா Undo பண்ணி "நீக்கும் அளவு"-ஐ மாத்துங்க.');
    changed();
  }

  function trim(silent) {
    if (!cur) return;
    const w = cur.width, h = cur.height, d = cur.getContext('2d').getImageData(0, 0, w, h).data;
    let x0 = w, y0 = h, x1 = -1, y1 = -1;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (d[(y * w + x) * 4 + 3] > 10) {
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    if (x1 < 0) return;
    const pad = Math.round(Math.max(x1 - x0, y1 - y0) * 0.03);
    x0 = Math.max(0, x0 - pad); y0 = Math.max(0, y0 - pad); x1 = Math.min(w - 1, x1 + pad); y1 = Math.min(h - 1, y1 + pad);
    if (x0 === 0 && y0 === 0 && x1 === w - 1 && y1 === h - 1) { if (!silent) status('ஏற்கனவே trim ஆகியிருக்கு'); return; }
    if (!silent) push();
    const c = document.createElement('canvas'); c.width = x1 - x0 + 1; c.height = y1 - y0 + 1;
    c.getContext('2d').drawImage(cur, x0, y0, c.width, c.height, 0, 0, c.width, c.height); cur = c;
    if (!silent) { status('காலி இடம் நீக்கியாச்சு'); changed(); }
  }

  function undo() { if (!hist.length) { status('Undo பண்ண எதுவும் இல்லை'); return; } cur = hist.pop(); cropMode = false; sel = null; status('Undo ஆச்சு'); changed(); }
  function reset() { if (!orig) return; push(); cur = clone(orig); cropMode = false; sel = null; status('Original logo'); changed(); }
  const dataURL = () => cur ? cur.toDataURL('image/png') : '';
  const toBlob = cb => cur ? cur.toBlob(cb, 'image/png') : cb(null);
  enable(false); draw();
  return { load, toggleCrop, cropping, removeBg, trim, undo, reset, dataURL, toBlob, has: () => !!cur };
};
