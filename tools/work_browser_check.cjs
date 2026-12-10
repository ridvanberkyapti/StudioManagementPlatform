// Run through work_browser_check.py. Only the named loopback demo accepts writes.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const f = JSON.parse(fs.readFileSync(0, 'utf8'));
const origin = f.provision ? f.url : 'http://127.0.0.1:8002';
assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
const out = path.join(__dirname, '../docs/frontend-4b');
fs.mkdirSync(out, {recursive: true});
const checked = new Set();
const errors = new Set();
let stage = 'Chrome';
const desktop = {width: 1440, height: 950};
const widths = [360, 390, 768, 1024, 1440, 1920];
const shot = (p, name) => p.screenshot({path: path.join(out, name+'.png'), animations:'disabled'});
const form = p => p.locator('form.work-form');

async function visit(p, url, expected=200) {
  const response = await p.goto(origin + url);
  assert.equal(response.status(), expected, url);
}
async function screen(p, name, picture=false) {
  if (checked.has(name)) return;
  for (const mode of ['light','dark']) {
    await p.selectOption('#theme', mode);
    for (const width of widths) {
      await p.setViewportSize({width,height:width<400 ? 844 : 950});
      const result = await p.evaluate(() => ({
        width: document.documentElement.scrollWidth, viewport: innerWidth,
        theme: document.documentElement.dataset.bsTheme,
      }));
      assert.equal(result.theme, mode);
      assert(result.width <= result.viewport, name+' / '+width+' / '+result.width);
      if (picture && width===1440 && (mode==='light' || name==='butce')) await shot(p,name+'-'+mode);
      if (name==='projeler' && width===390 && mode==='dark') {
        const area = p.locator('.table-scroll');
        assert(await area.evaluate(e=>{e.scrollLeft=130;return e.scrollLeft>0;}));
        await shot(p,'mobil-projeler-koyu');
      }
    }
  }
  await p.setViewportSize(desktop);
  await p.selectOption('#theme','light');
  checked.add(name);
}
async function pageFor(browser, role) {
  const ctx=await browser.newContext({viewport:desktop,reducedMotion:'reduce'});
  const p=await ctx.newPage();
  p.on('pageerror', e=>errors.add(e.name));
  p.setDefaultTimeout(7000);
  await visit(p,'/');
  assert((await ctx.cookies()).some(c=>c.name==='studio_4b_csrf'), 'Demo çerezi yok');
  await p.fill('#email',f.accounts[role][0]);
  await p.fill('#password',f.accounts[role][1]);
  await p.locator('.login-form .primary').click();
  await p.waitForURL('**/panel/');
  assert((await ctx.cookies()).some(c=>c.name==='studio_4b_session'));
  if (['admin','finance'].includes(role)) {
    await p.locator('.org-menu summary').click();
    await p.locator('.org-menu form[action="/organizasyon/'+f.org+'/"] button').click();
  }
  return p;
}
async function fill(p, values) {
  for (const [name,value] of Object.entries(values)) {
    const field = form(p).locator('[name="'+name+'"]');
    if (Array.isArray(value)) {
      for (const item of value) await form(p).locator('input[name="'+name+'"][value="'+item+'"]').check();
    } else if (typeof value==='boolean') {
      await field.setChecked(value);
    } else if ((await field.evaluate(el=>el.tagName))==='SELECT') {
      await field.selectOption(String(value));
    } else await field.fill(String(value));
  }
}
async function submit(p, {invalid=false, modal=false}={}) {
  const confirm=await form(p).getAttribute('data-confirm');
  const post=p.waitForResponse(r=>r.request().method()==='POST' && r.url().startsWith(origin),{timeout:9000});
  await form(p).locator('button[type=submit]').click();
  if (confirm) {
    const dialog=p.locator('#confirmation[open]');
    await dialog.waitFor();
    if(modal) {
      await shot(p,'kritik-islem');
      await p.setViewportSize({width:360,height:844});
      const box=await dialog.boundingBox();
      assert(box.x>=0 && box.x+box.width<=360);
      await p.keyboard.press('Escape');
      assert(await form(p).locator('button[type=submit]').evaluate(b=>b===document.activeElement));
      await p.setViewportSize(desktop);
      await form(p).locator('button[type=submit]').click();
    }
    await dialog.locator('[data-accept]').click();
  }
  const result=await post;
  await p.waitForLoadState();
  if(invalid) {
    assert.equal(result.status(),200);
    assert(await form(p).locator('.errorlist').count()>0);
  } else {
    assert.equal(result.status(),302,(await form(p).locator('.errorlist').allTextContents()).join(' '));
    await p.waitForURL(url=>url.pathname===new URL(result.headers().location,origin).pathname);
  }
}
async function openForm(p,url,name,values,picture=false) {
  await visit(p,url);
  await screen(p,name,picture);
  await fill(p,values);
}
async function run(browser) {
  stage='A · organizasyon ve üye';
  const a=await pageFor(browser,'admin');
  await visit(a,'/studyo/'); await screen(a,'studyo');
  await visit(a,'/studyo/duzenle/'); await screen(a,'studyo-ayarlari');
  await openForm(a,'/uyeler/yeni/','uye-ekle',{full_name:'Oyun Sanatçısı '+f.code,email:f.code.toLowerCase()+'@studio.example.invalid',role:'member'});
  await submit(a);
  const memberUrl=await a.getByRole('link',{name:'Oyun Sanatçısı '+f.code,exact:true}).getAttribute('href');
  await screen(a,'uyeler',true);
  await openForm(a,memberUrl,'uyelik',{role:'sales'});
  await submit(a);
  stage='A · proje, platform ve görev';
  await openForm(a,'/projeler/yeni/','proje-formu',{code:f.code,name:'Ay Işığı '+f.code,kind:'client_codev',manager_id:f.manager,budget_base:'500',platforms:['web']},true);
  await submit(a,{invalid:true}); await shot(a,'form-hatasi');
  await fill(a,{client_party_id:f.party}); await submit(a);
  const project=new URL(a.url()).pathname;
  assert.match(project,/^\/projeler\/[0-9a-f-]{36}\/$/);
  await screen(a,'proje-detayi',true);
  await visit(a,'/projeler/'); await screen(a,'projeler',true);
  await visit(a,project+'duzenle/'); await screen(a,'proje-duzenle');
  await openForm(a,project+'ekip/yeni/','ekip-ata',{member_id:f.member,project_role:'member'});
  await submit(a);
  await screen(a,'proje-ekibi',true);
  const assignment=await a.getByRole('link',{name:'Demo Member',exact:true}).getAttribute('href');
  await visit(a,assignment); await screen(a,'ekip-duzenle');
  await openForm(a,project+'platformlar/','platformlar',{platforms:['web','steam']});
  await submit(a);
  await visit(a,'/gorevler/yeni/'); await screen(a,'gorev-projesi');
  await openForm(a,project+'gorev/yeni/','gorev-olustur',{title:'Işık geçişini ayarla',priority:'high',status:'todo',owner_member_id:f.member,estimate_minutes:'45',due_date:f.week});
  await submit(a);
  const task=new URL(a.url()).pathname;
  await screen(a,'gorev-detayi',true);
  console.log('A geçti: üye, proje, ekip, platform, görev.');
  stage='B · görev ve süre';
  const m=await pageFor(browser,'member');
  await visit(m,'/gorevler/?project='+project.split('/')[2]); await screen(m,'gorevler',true);
  assert(await m.getByRole('link',{name:'Işık geçişini ayarla',exact:true}).count());
  await openForm(m,task+'duzenle/','gorev-duzenle',{status:'in_progress'},true); await submit(m);
  await visit(m,'/sureler/yeni/'); await screen(m,'sure-projesi');
  await openForm(m,project+'sure/yeni/','sure-olustur',{work_date:f.week,minutes:60,task_id:task.split('/')[2],note:'Işık denemesi'});
  await submit(m);
  const entry=new URL(m.url()).pathname;
  await screen(m,'sure-detayi');
  assert(!/hourly_base|rate_snapshot|Saatlik maliyet/.test(await m.content()));
  await openForm(m,entry+'submit/','sure-gonder',{}); await submit(m);
  await visit(m,'/sureler/'); await screen(m,'sureler',true);
  console.log('B geçti: görev durumu, kişisel süre ve onaya gönderim.');
  stage='C · proje, onay ve plan';
  const pm=await pageFor(browser,'project_manager');
  await visit(pm,project); await visit(pm,task+'duzenle/');
  await fill(pm,{priority:'urgent'}); await submit(pm);
  await visit(pm,'/sureler/onay/'); await screen(pm,'onay-merkezi',true);
  await openForm(pm,entry+'return/','sure-iade',{reason:'Ölçümü kontrol edin'}); await submit(pm,{modal:true});
  await openForm(m,entry+'duzenle/','sure-duzenle',{minutes:90}); await submit(m);
  await visit(m,entry+'submit/'); await submit(m);
  await openForm(pm,entry+'approve/','sure-onay',{}); await submit(pm);
  await visit(pm,entry+'correct/'); await screen(pm,'sure-duzelt');
  await openForm(a,'/kapasite/duzenle/','kapasite-gir',{member_id:f.member,week_start:f.week,hours:'8'}); await submit(a);
  await visit(pm,'/atamalar/yeni/?week='+f.week); await screen(pm,'atama-projesi');
  await openForm(pm,project+'atama/','atama',{member_id:f.member,week_start:f.week,hours:10});
  await submit(pm,{invalid:true});
  await fill(pm,{reason:'Teslim haftası'}); await submit(pm);
  assert((await pm.locator('body').innerText()).includes('Kapasite aşıldı'));
  await screen(pm,'haftalik-kapasite',true);
  await visit(pm,'/atamalar/?week='+f.week); await screen(pm,'atamalar');
  console.log('C geçti: iade, yeniden gönderim, onay ve gerekçeli kapasite aşımı.');
  stage='D · tarife, gider, bütçe ve dışa aktarma';
  const fin=await pageFor(browser,'finance');
  await openForm(fin,'/tarifeler/yeni/','tarife-ekle',{member_id:memberUrl.split('/')[2],valid_from:f.week,hourly_base:'64.50'}); await submit(fin);
  await screen(fin,'tarifeler',true);
  await fin.getByRole('link',{name:'Oyun Sanatçısı '+f.code,exact:true}).click(); await screen(fin,'tarife-duzenle');
  await visit(a,project+'tarife/'+f.member+'/'); await screen(a,'proje-tarifesi');
  await visit(fin,'/giderler/yeni/'); await screen(fin,'gider-projesi');
  await openForm(fin,project+'gider/yeni/','gider-olustur',{expense_type:'license',description:'Ses paketi lisansı',incurred_on:f.week,
    amount_original:'12.50',currency:'USD',fx_rate:'2',fx_date:f.week,fx_source:'Sentetik kur'}); await submit(fin);
  const expense=new URL(fin.url()).pathname;
  await screen(fin,'gider-detayi');
  await visit(fin,expense+'duzenle/'); await screen(fin,'gider-duzenle');
  await visit(fin,expense+'approve/'); await screen(fin,'gider-onay'); await submit(fin);
  await visit(fin,'/giderler/'); await screen(fin,'giderler',true);
  await visit(fin,'/maliyet/'); await screen(fin,'rapor-projesi');
  await visit(fin,project+'maliyet/'); await screen(fin,'butce',true);
  const facts=await fin.locator('.work-facts').innerText();
  for(const value of ['500.00','180.00','25.00','205.00','295.00']) assert(facts.includes(value+' TRY'),value);
  const csv='/rapor/'+f.org+'/costs.csv?project='+project.split('/')[2];
  for(const fmt of ['csv','pdf']) {
    const res=await fin.request.get(origin+csv.replace('costs.csv','costs.'+fmt));
    assert.equal(res.status(),200);
    assert((await res.body()).includes(Buffer.from(fmt==='csv'?'205.00':'%PDF')));
  }
  await openForm(fin,expense+'void/','gider-iptal',{reason:'Lisans iadesi'}); await submit(fin);
  console.log('D geçti: 180 + 25 = 205 TRY, kalan 295 TRY, CSV/PDF ve iptal.');
  stage='E · erişim ve arşiv';
  await visit(a,'/projeler/'+f.foreign+'/',404);
  await visit(m,'/tarifeler/',403);
  assert.equal((await m.request.get(origin+csv)).status(),403);
  await visit(m,task+'duzenle/');
  const token=await form(m).locator('[name=csrfmiddlewaretoken]').inputValue();
  assert.equal((await m.request.post(origin+'/tarifeler/yeni/',{form:{csrfmiddlewaretoken:token,workspace_id:f.org}})).status(),403);
  for(const role of ['sales','client','tester']) {
    const p=await pageFor(browser,role);
    await visit(p,'/uyeler/',403); await visit(p,'/tarifeler/',403);
    await visit(p,'/projeler/',role==='sales'?200:403);
    await p.context().close();
  }
  for(const state of ['planned','active','completed','archived']) {
    await openForm(a,project+'durum/','proje-durumu',{state}); await submit(a);
  }
  assert((await a.locator('body').innerText()).includes('salt okunur'));
  await visit(a,project+'duzenle/',403);
  const demoMember='/uyeler/'+f.member+'/';
  try {
    await visit(a,demoMember); await fill(a,{active:false}); await submit(a);
    await visit(m,'/sureler/',403);
  } finally {
    await visit(a,demoMember); await fill(a,{active:true}); await submit(a);
  }
  assert.equal(errors.size,0,'Tarayıcı JavaScript hatası');
  console.log('E geçti: diğer stüdyo, rol, POST, arşiv, iptal edilen üyelik, dışa aktarım.');
  console.log('Chrome '+browser.version()+' · '+checked.size+' ekran × 2 tema × 6 genişlik.');
}

(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try {
    if(f.provision) {
      stage='Yetkili stüdyo oluşturma';
      const page=await pageFor(browser,'provisioner');
      await openForm(page,'/studyo/yeni/','studyo-olustur',{name:f.studioName,base_currency:'EUR',timezone:'UTC'});
      await submit(page);
      assert((await page.locator('h1').innerText()).includes(f.studioName));
      console.log('Stüdyo oluşturma: 2 tema × 6 genişlik ve yetkili HTTP POST.');
    } else await run(browser);
  }
  finally {await browser.close();}
})().catch(e=>{
  console.error(stage+' başarısız · '+e.message.split('Call log:')[0].slice(0,800));
  process.exitCode=1;
});
