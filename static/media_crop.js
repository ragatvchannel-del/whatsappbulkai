/* Image framer for WhatsApp media: pick a ratio (Instagram 1:1 / 4:5, 9:16, 16:9 or original), drag to move, slider to zoom.
   Exports a JPEG under WhatsApp's 5 MB image limit. Runs in the browser only. */
window.MediaCrop = function (canvas, onChange) {
  const SIZES = { "1:1": [1080, 1080], "4:5": [1080, 1350], "9:16": [1080, 1920], "16:9": [1920, 1080] };
  const ctx = canvas.getContext("2d");
  let img = null, ratio = "1:1", zoom = 1, ox = 0, oy = 0, drag = null;

  function dims() {
    if (ratio === "orig" && img) { const s = Math.min(1, 1920 / Math.max(img.width, img.height)); return [Math.round(img.width * s), Math.round(img.height * s)]; }
    return SIZES[ratio] || SIZES["1:1"];
  }
  function draw() {
    const [W, H] = dims(); canvas.width = W; canvas.height = H;
    ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, W, H);
    if (!img) return;
    const base = Math.max(W / img.width, H / img.height) * zoom, w = img.width * base, h = img.height * base;
    const maxX = Math.max(0, (w - W) / 2), maxY = Math.max(0, (h - H) / 2);
    ox = Math.max(-maxX, Math.min(maxX, ox)); oy = Math.max(-maxY, Math.min(maxY, oy));
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(img, (W - w) / 2 + ox, (H - h) / 2 + oy, w, h);
    if (onChange) onChange();
  }
  const pt = e => { const r = canvas.getBoundingClientRect(); return [(e.clientX - r.left) * canvas.width / r.width, (e.clientY - r.top) * canvas.height / r.height]; };
  canvas.addEventListener("pointerdown", e => { if (!img) return; drag = pt(e).concat([ox, oy]); canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener("pointermove", e => { if (!drag) return; const [x, y] = pt(e); ox = drag[2] + (x - drag[0]); oy = drag[3] + (y - drag[1]); draw(); });
  canvas.addEventListener("pointerup", () => { drag = null; });
  canvas.style.touchAction = "none"; canvas.style.cursor = "grab";

  return {
    load(file) {
      return new Promise((res, rej) => {
        if (!/^image\/(png|jpeg|webp)$/.test(file.type)) return rej(new Error("type"));
        const u = URL.createObjectURL(file), i = new Image();
        i.onload = () => { img = i; zoom = 1; ox = oy = 0; draw(); URL.revokeObjectURL(u); res(); };
        i.onerror = () => rej(new Error("image")); i.src = u;
      });
    },
    setRatio(r) { ratio = r; ox = oy = 0; draw(); },
    setZoom(z) { zoom = Math.max(1, z); draw(); },
    has: () => !!img,
    toFile(name) {
      return new Promise(res => {
        let q = 0.9; const go = () => canvas.toBlob(b => { if (b.size > 4.8 * 1024 * 1024 && q > 0.5) { q -= 0.1; go(); } else res(new File([b], (name || "image") + ".jpg", { type: "image/jpeg" })); }, "image/jpeg", q);
        go();
      });
    },
    dataURL: () => canvas.toDataURL("image/jpeg", 0.8)
  };
};
