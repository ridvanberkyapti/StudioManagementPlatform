const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const f = JSON.parse(fs.readFileSync(0,'utf8'));
const origin = 'http://127.0.0.1:8006';
const {login,visit,command,picture,id,errors} = require('./workspace_browser.cjs')({
  accounts:f.accounts, origin, cookie:'studio_4f_csrf',out:path.join(__dirname,'../docs/frontend-4f')
});

async function checkDownload(page,fmt) {
  const [download] = await Promise.all([page.waitForEvent('download'),page.getByRole('link',{name:fmt.toUpperCase()+' indir'}).click()]);
  assert.equal(await download.failure(),null);
  const bytes = fs.readFileSync(await download.path());
  assert.equal(download.suggestedFilename(),'receivables.'+fmt);
  if(fmt==='pdf') assert.equal(bytes.subarray(0,4).toString(),'%PDF');
  else {assert.match(bytes.toString(),/EUR/);assert.doesNotMatch(bytes.toString(),/USD/);}
}
async function run(browser) {
  const admin = await login(browser,'admin');
  const sales = await login(browser,'sales');
  const tester = await login(browser,'tester');
  await visit(admin,'/raporlar/');
  assert.equal(await admin.locator('.report-item').count(),9);
  await picture(admin,'rapor-merkezi','light',1440);
  await admin.getByRole('link',{name:/Sözleşme ve açık alacak/}).click();
  await admin.locator('a[href="/ticari-rapor/'+f.project+'/"]').click();
  await admin.locator('input[name="currency"]').fill('EUR');
  await admin.getByRole('button',{name:'Uygula'}).click();
  await checkDownload(admin,'csv');
  await checkDownload(admin,'pdf');
  const detail='/bildirim/'+f.org+'/'+f.notice+'/';
  await visit(sales,'/bildirimler/?state=unread');
  await picture(sales,'bildirim-merkezi','dark',390);
  await sales.locator('a[href="'+detail+'"]').click();
  await sales.getByRole('link',{name:'İlgili kaydı aç'}).click();
  assert.equal(id(sales),f.opportunity);
  await visit(sales,detail);
  await sales.getByRole('button',{name:'Okundu olarak işaretle'}).click();
  await visit(sales,'/bildirimler/?state=read');
  assert.equal(await sales.locator('a[href="'+detail+'"]').count(),1);
  await command(admin,'/firsatlar/'+f.opportunity+'/duzenle/',{owner_member_id:''});
  await visit(sales,detail,404);
  await command(admin,'/dosyalar/yeni/',{name:'Ses planı '+f.key,kind:'document',external_url:'https://studio.example.invalid/4f/'+f.key,
    version_ref:'rev-1',project_id:f.project,visibility:'internal'});
  const file='/dosyalar/'+id(admin)+'/';
  await command(admin,file+'arsiv/');
  assert.match(await admin.locator('main').innerText(),/Arşiv/);
  await visit(admin,'/denetim/?action=files.archive');
  const event=admin.locator('table a').first();
  await event.click();
  assert.match(await admin.locator('main').innerText(),/archived = Evet/);
  await picture(admin,'denetim-kaydi','dark',1440);
  await visit(tester,file,404);
  await visit(tester,'/denetim/',403);
  await visit(tester,'/raporlar/',403);
  assert.deepEqual(errors,[]);
}
(async()=>{const browser=await chromium.launch({channel:'chrome',headless:true});try{await run(browser);}finally{await browser.close();}})()
.catch(e=>{console.error(e.message.split('Call log:')[0].slice(0,600));process.exitCode=1;});
