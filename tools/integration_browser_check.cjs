const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const {accounts, project} = JSON.parse(fs.readFileSync(0, 'utf8'));
const {login, visit, picture, errors} = require('./workspace_browser.cjs')({
  accounts, origin: 'http://127.0.0.1:8007', cookie: 'studio_5_csrf',
  out: path.join(__dirname, '../docs/phase-5')
});

async function check(browser) {
  const page = await login(browser, 'admin');
  await visit(page, '/firmalar/aktar/');
  const rows = [{name: 'Örnek Piksel Entegrasyon Stüdyosu', kind: 'studio'}];
  await page.locator('#party-file').setInputFiles({
    name: 'firmalar.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(rows))
  });
  await page.getByRole('button', {name:'Önizle'}).click();
  await page.getByRole('button', {name:'1 firmayı kaydet'}).waitFor();
  await picture(page, 'firma-onizleme', 'light', 1280);
  await visit(page, '/projeler/' + project + '/maliyet/');
  for (const format of ['json', 'xlsx']) {
    const [download] = await Promise.all([
      page.waitForEvent('download'), page.getByRole('link', {name:format.toUpperCase() + ' indir'}).click()
    ]);
    assert.equal(await download.failure(), null);
    const data = fs.readFileSync(await download.path());
    if (format === 'json') assert.ok(JSON.parse(data).length);
    else assert.equal(data.subarray(0, 2).toString(), 'PK');
  }
  await picture(page, 'maliyet-aktarimi', 'dark', 1440);
  assert.deepEqual(errors, []);
}

(async () => {
  const browser = await chromium.launch({channel:'chrome', headless:true});
  try { await check(browser); } finally { await browser.close(); }
})().catch(error => {console.error(error.name); process.exitCode = 1;});
