// Đổi top.svg/bottom.svg (render_gerber.py) sang PNG 1800 px bằng Chromium của Playwright.
// Chạy: NODE_PATH=$(npm root -g) node tools/board/svg2png.js
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
const DIR = path.join(__dirname, "../../data/board/mcu-sp8t");
(async () => {
  const b = await chromium.launch();
  for (const side of ["top", "bottom"]) {
    const svg = fs.readFileSync(path.join(DIR, side + ".svg"), "utf8").replace(/width="[^"]*mm" height="[^"]*mm"/, 'width="1800" height="1553"');
    const p = await b.newPage({ viewport: { width: 1800, height: 1553 } });
    await p.setContent(`<!doctype html><body style="margin:0;background:#fff">${svg}</body>`);
    await p.screenshot({ path: path.join(DIR, side + ".png") });
    await p.close();
  }
  await b.close();
})();
