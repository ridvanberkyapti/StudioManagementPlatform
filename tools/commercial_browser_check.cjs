// Run via commercial_browser_check.py with the isolated demo fixture on stdin.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const f = JSON.parse(fs.readFileSync(0,'utf8'));
const base = 'http://127.0.0.1:8003';
const out = path.join(__dirname,'../docs/frontend-4c');
fs.mkdirSync(out,{recursive:true});
const desktop = {width:1440,height:950};
const visited = new Set();
const errors = [];
let stage;
const pathname = p => new URL(p.url()).pathname;
const id = url => url.split('/').filter(Boolean).at(-1);
const snap = (p,name) => p.screenshot({path:path.join(out,name+'.png'),animations:'disabled'});
async function visit(p,url,status=200) {
  const res=await p.goto(base+url);
  assert.equal(res.status(),status,url);
}
async function account(browser,role) {
  const ctx=await browser.newContext({viewport:desktop,reducedMotion:'reduce'});
  const p=await ctx.newPage();
  p.on('pageerror', e=>errors.push(e.name));
  await visit(p,'/');
  assert((await ctx.cookies()).some(c=>c.name==='studio_4c_csrf'));
  await p.fill('#email',f.accounts[role][0]); await p.fill('#password',f.accounts[role][1]);
  await p.locator('.login-form .primary').click(); await p.waitForURL('**/panel/');
  if(role==='finance') {
    await p.locator('.org-menu summary').click();
    await p.locator('.org-menu form[action="/organizasyon/'+f.org+'/"] button').click();
  }
  return p;
}
async function layout(p,name,picture=false) {
  if(visited.has(name)) return;
  for (const theme of ['light','dark']) {
    await p.selectOption('#theme',theme);
    for (const width of [360,390,768,1024,1440,1920]) {
      await p.setViewportSize({width,height:width<400?844:950});
      assert(await p.evaluate(t=>document.documentElement.dataset.bsTheme===t &&
        document.documentElement.scrollWidth<=innerWidth,theme),name+' / '+width+' / '+theme);
      if (picture && width===1440 && (theme==='light'||name==='ticari-rapor')) await snap(p,name+'-'+theme);
      if(name==='musteri-alani' && width===390 && theme==='dark') await snap(p,'mobil-portal-koyu');
    }
  }
  await p.setViewportSize(desktop); await p.selectOption('#theme','light');
  visited.add(name);
}
async function open(p,url,name,picture=false) {
  await visit(p,url); await layout(p,name,picture);
}
async function command(p,url,fields={},options={}) {
  await visit(p,url);
  if(options.name) await layout(p,options.name,options.picture);
  const form=p.locator('form.work-form');
  for(const [name,value] of Object.entries(fields)) {
    const field=form.locator('[name="'+name+'"]');
    if(typeof value==='boolean') await field.setChecked(value);
    else if(await field.evaluate(el=>el.tagName==='SELECT')) await field.selectOption(String(value));
    else await field.fill(String(value));
  }
  if(options.before) await options.before(p);
  const needsConfirm=await form.getAttribute('data-confirm');
  const response=p.waitForResponse(r=>r.request().method()==='POST' && r.url()===base+url);
  await form.locator('button[type=submit]').click();
  if(needsConfirm) {
    const dialog=p.locator('#confirmation[open]');
    await dialog.waitFor();
    if(options.modal) {
      await snap(p,options.modal);
      await p.keyboard.press('Escape');
      assert(await form.locator('button[type=submit]').evaluate(el=>el===document.activeElement));
      await form.locator('button[type=submit]').click();
    }
    await dialog.locator('[data-accept]').click();
  }
  const r=await response;
  if(options.invalid) {
    assert.equal(r.status(),200,url);
    await form.locator('.errorlist').first().waitFor();
    return pathname(p);
  }
  if(r.status()!==302) throw Error(url+' HTTP '+r.status()+' '+(await form.locator('.errorlist').allTextContents()).join(' '));
  const target=new URL(r.headers().location,base).pathname;
  await p.waitForURL(base+target);
  return target;
}
async function run(browser) {
  stage='A · Sözleşme';
  const a=await account(browser,'admin');
  const customer=await account(browser,'approver');
  const viewer=await account(browser,'client');
  const other=await account(browser,'other_client');
  const employee=await account(browser,'member');
  const finance=await account(browser,'finance');
  const fx={currency:'EUR',fx_rate:'40.2',fx_date:'2026-12-10',fx_source:'Örnek kur'};
  await open(a,'/projeler/'+f.project+'/','proje');
  await open(a,'/sozlesmeler/?project='+f.project,'sozlesmeler');
  const contract=await command(a,'/sozlesmeler/yeni/',{project_id:f.project,title:'Ay İskelesi üretim sözleşmesi'},{name:'sozlesme-olustur'});
  await command(a,contract+'duzenle/',{title:'Ay İskelesi üretim sözleşmesi'},{name:'sozlesme-duzenle'});
  await command(a,contract+'durum/',{status:'active'},{name:'sozlesme-durumu'});
  const terms={...fx,scope_text:'Oynanabilir iskele sahnesi',net_original:'200',tax_original:'40'};
  const old=await command(a,contract+'surum/yeni/',terms,{name:'surum-hazirla'});
  await command(a,old+'duzenle/',terms,{name:'surum-duzenle'});
  await command(a,old+'gonder/',{},{name:'surum-gonder'});
  const version=await command(a,contract+'surum/yeni/',{...terms,scope_text:'Oynanabilir iskele ve açılış sahnesi'});
  await command(a,version+'gonder/');
  await visit(a,old); assert((await a.locator('main').innerText()).includes('Yerini yeni sürüm aldı'));
  await open(customer,'/musteri/','musteri-alani',true);
  await command(customer,'/musteri/karar/version/'+id(version)+'/',{choice:'accept'},{name:'surum-karari'});
  await visit(a,version+'duzenle/',403);
  await open(a,contract,'sozlesme-detayi',true); await open(a,version,'surum-detayi',true);
  await visit(a,'/sozlesmeler/?project='+f.project); await snap(a,'sozlesme-listesi');
  stage='B · Teslimat';
  const deliver=await command(a,contract+'teslimat/yeni/',{title:'İskele sahnesi',acceptance_criteria:'Başlangıç sahnesi açılır.'},{name:'teslimat-olustur'});
  await command(a,deliver+'duzenle/',{title:'İskele sahnesi',acceptance_criteria:'Başlangıç sahnesi açılır.',description:'Kontrolcü ile iskele yürüyüşü.'},{name:'teslimat-duzenle'});
  await command(a,deliver+'durum/',{status:'in_progress'},{name:'teslimat-durumu'});
  await visit(viewer,deliver,404);
  await command(employee,deliver+'gonder/',{file_id:f.file,note:'İlk inceleme paketi'},{name:'kanit-gonder'});
  await command(a,deliver+'paylasim/',{client_visible:true},{name:'paylasim'});
  const decision='/musteri/karar/delivery/'+id(deliver)+'/';
  await open(customer,deliver,'musteri-teslimati',true);
  await command(customer,decision,{choice:'revision_required',comment:'İskele girişini aydınlatın.'},
    {name:'teslimat-karari',modal:'musteri-onay-penceresi',before:p=>snap(p,'revizyon-talebi')});
  await command(employee,deliver+'gonder/',{file_id:f.file,note:'Aydınlatma güncellendi.'});
  const stale=await customer.context().newPage();
  await visit(stale,decision);
  await stale.locator('form.work-form [name=submission_no]').evaluate(el=>el.value='1');
  await stale.locator('form.work-form button[type=submit]').click();
  await stale.locator('#confirmation [data-accept]').click();
  await stale.locator('.errorlist').first().waitFor(); await stale.close();
  await visit(viewer,decision,403);
  await command(customer,decision,{choice:'accept'});
  await open(a,deliver,'teslimat-detayi',true);
  await visit(a,deliver+'?sort=submission_no');
  await a.locator('.table-scroll').screenshot({path:path.join(out,'gonderim-gecmisi.png')});
  await open(a,'/teslimatlar/?project='+f.project,'teslimat-listesi',true);
  stage='C · Ek iş';
  const req=await command(customer,contract+'talep/yeni/',{title:'İkinci iskele',classification:'extra',description:'İkinci bir iskele ekleyin.',deliverable_id:id(deliver)},{name:'talep-ac'});
  await command(a,req+'durum/',{status:'reviewing'},{name:'talep-durumu'});
  const quote=await command(a,req+'teklif/yeni/',{...fx,delivery_effect_days:3},{name:'teklif-hazirla',picture:true});
  const item={description:'İskele modeli',quantity:'2',unit_price:'75',effort_minutes:'120'};
  await command(a,quote+'kalem/yeni/',item,{name:'kalem-ekle'});
  const itemLink=await a.getByRole('link',{name:'İskele modeli',exact:true}).getAttribute('href');
  await command(a,itemLink,item,{name:'kalem-duzenle'});
  await command(a,quote+'kalem/yeni/',{description:'Sesler',quantity:1,unit_price:50,effort_minutes:60});
  await command(a,quote+'gonder/',{},{name:'teklif-gonder'});
  await command(customer,'/musteri/karar/quote/'+id(quote)+'/',{choice:'accept'},{name:'teklif-karari'});
  await visit(a,itemLink,403);
  await open(customer,req,'ek-is-talebi',true); await open(a,quote,'teklif-kalemleri',true);
  await open(a,'/ek-is/?project='+f.project,'talepler'); await open(a,'/teklifler/?project='+f.project,'teklifler');
  stage='D · Alacak ve tahsilat';
  const bill=await command(finance,deliver+'alacak/yeni/',{...fx,source:'q:'+id(quote),description:'İskele yapımı',net_original:200,tax_original:40},{name:'alacak-olustur'});
  await command(finance,bill+'durum/',{status:'ready'},{name:'alacak-durumu'});
  await command(finance,bill+'durum/',{status:'recorded'});
  const pay=async (n,suffix)=>command(finance,'/odemeler/yeni/',{...fx,client_party_id:f.party,paid_on:'2026-12-10',amount_original:n,external_ref:f.code+suffix},{name:'odeme-kaydet'});
  const p1=await pay(100,'-1');
  const allocate=p=>p+'tahsis/'+id(bill)+'/';
  await open(finance,p1,'odeme-detayi');
  await open(finance,p1+'alacak-sec/','alacak-sec');
  await open(finance,bill+'odeme-sec/','odeme-sec');
  await command(finance,allocate(p1),{amount:100},{name:'tahsis',picture:true});
  const report='/ticari-rapor/'+f.project+'/?currency=EUR';
  await open(finance,report,'ticari-rapor',true);
  assert.match(await finance.locator('main table').innerText(),/140[,.]00 EUR/);
  const p2=await pay(200,'-2');
  await command(finance,allocate(p2),{amount:141},{invalid:true}); await snap(finance,'tahsis-hatasi');
  await command(finance,allocate(p2),{amount:40});
  await visit(finance,p2);
  const reverse=await finance.getByRole('link',{name:'Geri al',exact:true}).getAttribute('href');
  await command(finance,reverse,{reason:'Örnek tahsis düzeltmesi'},{name:'ters-islem'});
  await open(finance,p2+'iptal/','odeme-iptali');
  await open(finance,bill,'alacak-detayi');
  await open(finance,'/alacaklar/?project='+f.project,'alacak-listesi',true);
  await open(finance,'/odemeler/?q='+f.code,'odeme-listesi',true);
  await open(finance,'/ticari-rapor/','rapor-sec');
  await visit(finance,report);
  await snap(finance,'ticari-rapor-light');
  await finance.selectOption('#theme','dark'); await snap(finance,'ticari-rapor-dark');
  await finance.selectOption('#theme','light');
  for(const fmt of ['csv','pdf']) {
    const url=await finance.getByRole('link',{name:fmt.toUpperCase()+' indir'}).getAttribute('href');
    const resp=await finance.request.get(base+url);
    assert.equal(resp.status(),200); const body=await resp.body();
    if(fmt==='pdf') assert.equal(body.subarray(0,4).toString(),'%PDF');
    else assert.match(body.toString(),/140\.00/);
    assert.equal((await viewer.request.get(base+url)).status(),403);
  }
  stage='E · Müşteri portalı';
  await visit(other,deliver,404); await visit(viewer,req,404);
  await visit(viewer,contract+'talep/yeni/',403);
  await visit(viewer,'/maliyet/',403); await layout(viewer,'yetkisiz-erisim'); await snap(viewer,'yetkisiz-erisim');
  await visit(a,'/ticari-rapor/'+f.foreign+'/',404);
  await visit(customer,'/bildirimler/');
  const links=await customer.locator('main a[href^="/bildirim/"]').evaluateAll(es=>es.map(e=>e.getAttribute('href')));
  let notice;
  for(const link of links) {
    await visit(customer,link);
    if(await customer.locator('main a[href="'+deliver+'"]').count()) {notice=link;break;}
  }
  assert(notice,'Teslimat bildirimi');
  await layout(customer,'bildirim-detayi');
  await customer.locator('main form button[type=submit],main form button:not([type])').first().click();
  await customer.waitForURL('**/bildirimler/');
  await command(a,deliver+'paylasim/',{client_visible:false});
  await visit(customer,notice,404); await layout(customer,'paylasimi-kapanan-kayit'); await visit(customer,deliver,404);
  assert.deepEqual(errors,[]);
  console.log('Chrome A–E geçti. '+visited.size+' ekran × 2 tema × 6 genişlik; JS hatası 0.');
}
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try {await run(browser);}finally{await browser.close();}
})().catch(e=>{console.error(stage+' · '+e.message.split('Call log:')[0].slice(0,850));process.exitCode=1;});
