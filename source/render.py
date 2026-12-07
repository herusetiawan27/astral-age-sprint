#!/usr/bin/env python3
"""Deterministic frame-stepping renderer for Horor Desa shots.
Usage: render.py <shot> [<shot> ...] [--max-frames N]
Frames -> frames/shotNN/*.jpg ; per-shot mp4 -> renders/shotNN.mp4
"""
import asyncio, base64, os, subprocess, sys, time
from playwright.async_api import async_playwright

CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1148/chrome-linux/chrome")
BASE = os.path.expanduser("~/workspace/makefun/astral-age-sprint")
FPS = 24
W, H = 480, 854
FRAMES = {1: 1152}

INIT = """
window.__rafQ = [];
window.requestAnimationFrame = cb => { window.__rafQ.push(cb); return window.__rafQ.length; };
window.__vt = 0;
performance.now = () => window.__vt;
window.__stepFrame = (ms) => {
  window.__vt = ms;
  const q = window.__rafQ.splice(0, window.__rafQ.length);
  for (const cb of q) cb(ms);
  return document.querySelector('canvas').toDataURL('image/jpeg', 0.88);
};
"""

async def render_shot(p, browser, shot, max_frames=None):
    n = FRAMES[shot]
    if max_frames: n = min(n, max_frames)
    outdir = f"{BASE}/frames/shot{shot:02d}"
    os.makedirs(outdir, exist_ok=True)
    page = await browser.new_page(viewport={"width": W, "height": H})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)[:200]))
    await page.add_init_script(INIT)
    await page.goto(f"http://127.0.0.1:8381/scenes/scene.html")
    await page.wait_for_selector("canvas", timeout=30000)
    await page.wait_for_timeout(1200)
    await page.evaluate("() => { const b = document.getElementById('rec'); if (b) b.style.display = 'none'; }")
    t0 = time.time()
    for i in range(n):
        data = await page.evaluate(f"() => window.__stepFrame({(i * 1000 / FPS):.3f})")
        raw = base64.b64decode(data.split(",", 1)[1])
        with open(f"{outdir}/f{i:04d}.jpg", "wb") as f:
            f.write(raw)
        if i % 48 == 0:
            print(f"  shot{shot:02d} frame {i}/{n} ({(time.time()-t0):.0f}s)", flush=True)
    dt = time.time() - t0
    print(f"shot{shot:02d}: {n} frames in {dt:.0f}s = {dt/n*1000:.0f} ms/frame; errors={errors[:2]}", flush=True)
    await page.close()
    if max_frames is None:
        out = f"{BASE}/renders/shot{shot:02d}.mp4"
        cmd = ["ffmpeg", "-v", "error", "-framerate", str(FPS), "-i", f"{outdir}/f%04d.jpg",
               "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), "-y", out]
        r = subprocess.run(cmd, capture_output=True, text=True)
        print(f"  -> {out} rc={r.returncode} {r.stderr[:200]}", flush=True)

async def main():
    max_frames = None
    raw = sys.argv[1:]
    if "--max-frames" in raw:
        k = raw.index("--max-frames")
        max_frames = int(raw[k + 1])
        del raw[k:k + 2]
    shots = [int(a) for a in raw]
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME,
            args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                  "--disable-dev-shm-usage", "--mute-audio"])
        for s in shots:
            await render_shot(p, browser, s, max_frames)
        await browser.close()
    print("WORKER DONE", shots, flush=True)

asyncio.run(main())
