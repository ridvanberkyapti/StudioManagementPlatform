// Real loopback HTTP, synthetic credentials supplied over stdin by ui_browser_check.py.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const fixture = JSON.parse(fs.readFileSync(0, 'utf8'));
const output = path.resolve(__dirname, '../docs/frontend-4a/after');
fs.mkdirSync(output, {recursive: true});
let stage = 'Chrome';
const desktop = {width: 1440, height: 900};
const checks = {
  finance: 'Açık alacaklar', project_manager: 'Yayın hazırlığı', member: 'Çalışma kayıtlarım',
  sales: 'Satış hattı', client: 'Paylaşılan teslimatlar', tester: 'Test davetlerim',
};
const capture = (p, name, fullPage = false) => p.screenshot({
  path: path.join(output, name + '.png'), animations: 'disabled', fullPage,
});
async function theme(p, mode, expected) {
  await p.selectOption('#theme', mode);
  await p.waitForFunction(t => document.documentElement.dataset.bsTheme === t, expected);
}
async function login(page, role) {
  await page.goto(fixture.url);
  const [email, password] = fixture.accounts[role];
  await page.fill('#email', email);
  await page.fill('#password', password);
  await page.locator('.login-form .primary').click();
  await page.waitForURL('**/panel/');
}
async function switchTo(p, org) {
  await p.locator('.org-menu summary').click();
  await p.locator('.org-menu form[action="/organizasyon/' + org + '/"] button').click();
}
async function fits(p) {
  assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Sayfa yatay taşıyor');
}
async function run(browser) {
  const context = await browser.newContext({viewport: desktop, colorScheme:'dark', reducedMotion:'reduce'});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.name));
  page.setDefaultTimeout(8000);
  await page.goto(fixture.url);
  stage = 'Giriş ve temalar';
  assert.equal(await page.locator('html').getAttribute('data-bs-theme'), 'light');
  await capture(page, '01-giris-acik');
  await page.click('#reveal');
  assert.equal(await page.getAttribute('#password', 'type'), 'text');
  await page.click('#reveal');
  await theme(page, 'dark', 'dark');
  await page.reload();
  assert.equal(await page.getAttribute('html','data-bs-theme'), 'dark');
  await capture(page, '02-giris-koyu');
  await theme(page, 'system', 'dark');
  await page.emulateMedia({colorScheme:'light'});
  await page.waitForFunction(() => document.documentElement.dataset.bsTheme === 'light');
  await theme(page, 'light', 'light');
  await login(page, 'admin');
  stage = 'Organizasyon ve yönetici';
  await switchTo(page, fixture.org);
  await page.getByText('Açık alacaklar', {exact:true}).first().waitFor();
  assert.equal(Math.round((await page.locator('aside').boundingBox()).width), 220);
  await capture(page, '03-yonetici-acik', true);
  await theme(page,'dark','dark');
  await capture(page, '04-yonetici-koyu', true);
  await theme(page,'light','light');
  await switchTo(page, fixture.second);
  await page.getByText('Test davetlerim', {exact:true}).waitFor();
  assert(!(await page.locator('body').innerText()).includes('DEMO-COST'));
  assert.equal(await page.getByText('Maliyet yönetimi', {exact:true}).count(), 0);
  await switchTo(page, fixture.org);
  await page.click('#collapse');
  await page.reload();
  assert.equal(Math.round((await page.locator('aside').boundingBox()).width), 64);
  await capture(page,'05-dar-menu');
  await page.click('#collapse');
  for (const width of [360,390,768,1024,1440,1920]) {
    stage = 'Responsive ' + width;
    await page.setViewportSize({width, height:width < 400 ? 844 : 900});
    await page.goto(fixture.url + '/panel/');
    await fits(page);
    const header = await page.locator('.bar').boundingBox();
    if (width < 400) {
      if (width === 390) await capture(page,'06-mobil-panel');
      await page.click('#collapse');
      const menu = await page.locator('#sidebar').boundingBox();
      assert(Math.abs(menu.y - header.y - header.height) <= 1, 'Mobil menü konumu');
      if (width === 390) await capture(page,'07-mobil-menu');
      await page.keyboard.press('Escape');
      assert.equal(await page.getAttribute('#collapse','aria-expanded'), 'false');
      for (const selector of ['.org-menu summary','.avatar']) {
        await page.locator(selector).click();
        const box = await page.locator('details[open] .popup').boundingBox();
        assert(box && box.x >= -1 && box.x + box.width <= width+1, 'Açılır menü taşıyor');
        await page.keyboard.press('Escape');
      }
    }
    await page.goto(fixture.url + '/bildirimler/?q=' + encodeURIComponent('Örnek bildirim'));
    await fits(page);
    if (width < 400) {
      assert(await page.locator('.table-scroll').evaluate(el => { el.scrollLeft = 100; return el.scrollLeft > 0; }));
    }
    console.log(width + ' px, header ' + header.height + ' px: OK');
  }
  stage = 'Bildirim tablosu';
  await page.setViewportSize(desktop);
  await page.locator('th a').click();
  assert.equal(await page.locator('th[aria-sort]').getAttribute('aria-sort'), 'ascending');
  await capture(page,'14-tablo');
  await page.getByRole('link',{name:'Sonraki'}).click();
  assert.equal(await page.locator('tbody tr').count(),2);
  await page.locator('input[name=q]').fill('adı bulunmayan örnek');
  await page.getByRole('button',{name:'Filtrele'}).click();
  await page.getByText('Bu seçimle eşleşen bildirim yok.').waitFor();
  stage = 'Form ve modal';
  await page.goto(fixture.url + '/arayuz-rehberi/');
  assert.equal(await page.locator('.chart-container meter').count(), 2);
  await page.getByRole('link',{name:'Form',exact:true}).click();
  await capture(page,'15-form');
  await page.getByRole('button',{name:'Formu doğrula'}).click();
  await page.getByText('İşaretli alanları kontrol edin.').waitFor();
  await page.locator('#id_title').fill('Sürüm denemesi');
  await page.locator('#id_format_0').check();
  await page.getByRole('button',{name:'Formu doğrula'}).click();
  await page.getByText('Örnek form doğrulandı.').waitFor();
  await theme(page, 'dark','dark');
  await capture(page,'17-form-koyu');
  await page.setViewportSize({width:360,height:800});
  await page.locator('.avatar').click();
  const logout = page.locator('form[data-confirm] button');
  await logout.click();
  const dialog = page.locator('dialog[open]');
  await dialog.waitFor();
  const box = await dialog.boundingBox();
  assert(box.x >= 0 && box.x + box.width <= 360);
  assert(await page.locator('[data-cancel]').evaluate(el => el === document.activeElement));
  await capture(page,'16-onay');
  await page.keyboard.press('Escape');
  await dialog.waitFor({state:'hidden'});
  assert(await logout.evaluate(el => el === document.activeElement));
  await logout.click();
  await page.locator('[data-accept]').click();
  await page.locator('.login-form').waitFor();
  assert.deepEqual(errors,[]);
  await context.close();
  let i = 8;
  for (const [role, title] of Object.entries(checks)) {
    stage = role;
    const ctx = await browser.newContext({viewport:desktop, reducedMotion:'reduce'});
    const p = await ctx.newPage();
    await login(p,role);
    await p.getByText(title, {exact:true}).first().waitFor();
    await fits(p);
    await capture(p,String(i++).padStart(2,'0') + '-' + role,true);
    await ctx.close();
  }
}
(async () => {
  const browser = await chromium.launch({channel:'chrome', headless:true});
  try {await run(browser); console.log('7 rol, 2 organizasyon, 3 tema, menüler, form ve tablo doğrulandı.');}
  finally {await browser.close();}
})().catch(e => {
  console.error(stage + ': ' + e.name + ' ' + e.message.split('\n')[0]);
  process.exitCode = 1;
});
