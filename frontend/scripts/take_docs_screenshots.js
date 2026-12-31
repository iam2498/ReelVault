import puppeteer from 'puppeteer-core';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const OUT_DIR = path.resolve(__dirname, '../../docs/screenshots');

async function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function capture() {
  console.log('Launching browser to capture updated ReelVault screenshots...');
  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--window-size=1440,960'],
  });

  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 1440, height: 960, deviceScaleFactor: 2 });

    // 1. Dashboard
    console.log('Navigating to http://localhost:5173/ ...');
    await page.goto('http://localhost:5173/', { waitUntil: 'networkidle2' });
    await sleep(2500);

    const dashboardPath = path.join(OUT_DIR, 'dashboard.png');
    await page.screenshot({ path: dashboardPath });
    console.log('Saved:', dashboardPath);

    // 2. Collection Picker popover on a card
    console.log('Opening CollectionPicker on first reel card...');
    const pickerBtn = await page.$('article button[title="Move to collection"]');
    if (pickerBtn) {
      await pickerBtn.click();
      await sleep(500);
      const pickerPath = path.join(OUT_DIR, 'collection_picker.png');
      await page.screenshot({ path: pickerPath });
      console.log('Saved:', pickerPath);
      await page.keyboard.press('Escape');
      await sleep(300);
    }

    // 3. Reel Detail Modal
    console.log('Clicking on first reel card...');
    const reelCards = await page.$$('article.reel-card');
    if (reelCards.length > 0) {
      await reelCards[0].click();
      await sleep(1500);

      const modalPath = path.join(OUT_DIR, 'reel_detail_modal.png');
      await page.screenshot({ path: modalPath });
      console.log('Saved:', modalPath);

      await page.keyboard.press('Escape');
      await sleep(500);
    }

    // 4. Hybrid Search Showcase
    console.log('Showcasing semantic search...');
    const searchInput = await page.$('#searchInput');
    if (searchInput) {
      await searchInput.type('party');
      await sleep(2500);
      const searchPath = path.join(OUT_DIR, 'search_filter.png');
      await page.screenshot({ path: searchPath });
      console.log('Saved:', searchPath);
    }

    console.log('Screenshots capture complete!');
  } finally {
    await browser.close();
  }
}

capture().catch((err) => {
  console.error('Error capturing screenshots:', err);
  process.exit(1);
});
