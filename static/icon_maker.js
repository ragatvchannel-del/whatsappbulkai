/* App icon maker: builds square PNG icons (512/192/180/32) from the brand — logo, initials or an uploaded image.
   Full-bleed square with content inside the 80% safe zone, so Android "maskable" and iOS rounding both look right. */
window.IconMaker = function () {
  const GOLD = { gold: ['#b8860b', '#f7e08a', '#d4af37'], silver: ['#8e9aa8', '#f1f5f9', '#c0c8d2'],
                 rose: ['#b76e79', '#f6d0c4', '#e0a899'], none: null };
  const loadImg = src => new Promise((res, rej) => { if (!src) return res(null); const i = new Image();
    i.onload = () => res(i); i.onerror = () => rej(new Error('image')); i.src = src; });
  const initials = n => (n || '?').trim().split(/\s+/).filter(w => /^[\p{L}\p{N}]/u.test(w)).slice(0, 2).map(w => [...w][0]).join('').toUpperCase() || '?';

  function paint(ctx, S, b, logo, up) {
    ctx.clearRect(0, 0, S, S);
    if (b.mode === 'upload' && up) {                      // custom icon: cover-fit
      const r = Math.max(S / up.width, S / up.height), w = up.width * r, h = up.height * r;
      ctx.drawImage(up, (S - w) / 2, (S - h) / 2, w, h); return;
    }
    const g = ctx.createLinearGradient(0, 0, S, S); g.addColorStop(0, b.c1); g.addColorStop(1, b.c2);
    ctx.fillStyle = g; ctx.fillRect(0, 0, S, S);
    const ring = GOLD[b.ol || 'gold'];
    if (ring) {
      const rg = ctx.createLinearGradient(0, 0, S, 0); rg.addColorStop(0, ring[0]); rg.addColorStop(.5, ring[1]); rg.addColorStop(1, ring[2]);
      ctx.strokeStyle = rg; ctx.lineWidth = S * .035; ctx.beginPath(); ctx.arc(S / 2, S / 2, S * .385, 0, Math.PI * 2); ctx.stroke();
    }
    if (b.mode === 'logo' && logo) {
      ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(S / 2, S / 2, S * .335, 0, Math.PI * 2); ctx.fill();
      const wide = logo.width / logo.height > 1.4, box = S * (wide ? .58 : .46);
      const r = Math.min(box / logo.width, box / logo.height), w = logo.width * r, h = logo.height * r;
      ctx.drawImage(logo, (S - w) / 2, (S - h) / 2, w, h);
    } else {
      const t = initials(b.name); ctx.fillStyle = '#fff'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.font = `700 ${S * (t.length > 1 ? .27 : .34)}px Poppins, "Noto Sans Tamil", FreeSans, sans-serif`;
      ctx.shadowColor = 'rgba(0,0,0,.25)'; ctx.shadowBlur = S * .02; ctx.fillText(t, S / 2, S * .52); ctx.shadowBlur = 0;
    }
  }

  async function render(b, size) {
    const [logo, up] = await Promise.all([loadImg(b.mode === 'logo' ? b.logoSrc : null).catch(() => null),
                                          loadImg(b.mode === 'upload' ? b.uploadSrc : null).catch(() => null)]);
    const c = document.createElement('canvas'); c.width = c.height = size;
    paint(c.getContext('2d'), size, b, logo, up);
    c.wideLogo = !!(logo && logo.width / logo.height > 1.6);     // UI can suggest cropping to the symbol
    return c;
  }
  async function sizes(b) {
    const big = await render(b, 512), out = {};
    for (const s of [512, 192, 180, 32]) {
      const c = document.createElement('canvas'); c.width = c.height = s; const x = c.getContext('2d');
      x.imageSmoothingQuality = 'high'; x.drawImage(big, 0, 0, s, s); out[s] = c.toDataURL('image/png');
    }
    return out;
  }
  return { render, sizes, initials };
};
