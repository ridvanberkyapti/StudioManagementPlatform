const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const input = JSON.parse(fs.readFileSync(0,'utf8'));
const {errors, id, visit, login, command, picture} = require('./workspace_browser.cjs')({
  origin:'http://127.0.0.1:8005', out:path.join(__dirname,'../docs/frontend-4e'),
  accounts:input.accounts, cookie:'studio_4e_csrf',
});

async function run(browser) {
  const admin = await login(browser,'admin');
  const name = 'Kıyı sesleri '+input.key;
  await command(admin,'/varliklar/yeni/',{name,category:'audio',visibility:'internal'});
  const asset = '/varliklar/'+id(admin)+'/';
  await command(admin,asset+'etiket/',{name:'Ortam sesi',action:'add'});
  const initial = {file_id:input.files.asset,version_label:'1.0',engine:'Godot',notes:'Sahil sahnesi için ortam kaydı.'};
  await command(admin,asset+'surum/',initial);
  const version = '/varlik-surumleri/'+id(admin)+'/';
  const license = {owner_party_id:input.owner,license_file_id:input.files.license,restrictions_text:'İç prototip kullanımı.'};
  await command(admin,version+'lisans/',{...license,reuse_status:'allowed'},true);
  await command(admin,version+'lisans/',{...license,reuse_status:'restricted'});
  await command(admin,version+'kullanim/',{project:input.project,purpose:'Sahil prototipi',exception_reason:'İç ses denemesi'});
  await command(admin,asset+'surum/',{version_label:'2.0',url:'https://studio.example.invalid/kutuphane/'+input.key,
    file_project:input.project,version_ref:'rev-2',engine:'Godot',notes:'Sahil dalgalarının yeni kaydı.'});
  await command(admin,version+'lisans/',{...license,reuse_status:'allowed',client_permission_note:'Demo sözleşmesinde yazılı izin'});
  await visit(admin,'/varliklar/?search='+encodeURIComponent(name));
  assert.equal(await admin.getByRole('link',{name,exact:true}).count(),1);
  await picture(admin,'varlik-katalogu','light',1440);
  await visit(admin,version);
  assert.match(await admin.locator('table').innerText(),/Kısıtlı[\s\S]*İzinli/);
  await picture(admin,'surum-lisans','dark',1440);

  const sales = await login(browser,'sales');
  await command(sales,'/firmalar/yeni/',{name:'Deniz Stüdyosu '+input.key,kind:'client'});
  const party = '/firmalar/'+id(sales)+'/';
  await command(sales,party+'kisi/',{name:'Demo temsilci'});
  const contact = id(sales);
  const title = 'Kıyı ortaklığı '+input.key;
  await command(sales,party+'firsat/',{title,type:'codev_sale',contact_id:contact,project_id:input.project,owner_member_id:input.sales,
    estimated_value_original:'1250.00',currency:'EUR'});
  const opp = '/firsatlar/'+id(sales)+'/';
  await command(sales,opp+'gorusme/',{channel:'meeting',summary:'Ortak geliştirme görüşüldü',contact_id:contact,
    next_action:'Prototipi sun',followup_on:input.today});
  await command(sales,opp+'materyal/',{file_id:input.files.deck,note:'Sentetik sunum kaydı'});
  assert.match(await sales.locator('table').innerText(),/rev-1/);
  await visit(sales,'/satis-takipleri/?queue=today&q='+encodeURIComponent(title));
  assert.equal(await sales.getByRole('link',{name:title,exact:true}).count(),1);
  for (const stage of ['contacted','materials_sent','meeting','proposal','won']) {
    await command(sales,opp+'asama/',{stage});
  }
  const conversion = {code:'KIYI-'+input.key,name:'Kıyı oyunu '+input.key,manager_id:input.manager};
  await command(sales,opp+'donusum/',conversion);
  const project = id(sales);
  await command(sales,opp+'donusum/',conversion);
  assert.equal(id(sales),project);
  await visit(sales,'/satis-hatti/');
  await picture(sales,'satis-hatti','light',390);

  await visit(sales,'/firmalar/'+input.foreign+'/',404);
  for (const role of ['client','tester']) {
    const page = await login(browser,role);
    for (const route of [version,version+'lisans/',opp,'/satis-hatti/']) {
      await visit(page,route,403);
      assert.doesNotMatch(await page.locator('body').innerText(),/studio\.example\.invalid\/4e\/license|1250/);
    }
  }
  assert.deepEqual(errors,[]);
}
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try { await run(browser); } finally { await browser.close(); }
})().catch(error=>{console.error(error.message.split('Call log:')[0].slice(0,600));process.exitCode=1;});
