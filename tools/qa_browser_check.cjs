const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const f = JSON.parse(fs.readFileSync(0,'utf8'));
const origin = 'http://127.0.0.1:8004';
const out = path.join(__dirname,'../docs/frontend-4d');
const {errors,id,visit,login,command,picture} = require('./workspace_browser.cjs')({
  origin,out,accounts:f.accounts,cookie:'studio_4d_csrf'
});
async function run(browser) {
  const a=await login(browser,'admin'), t=await login(browser,'tester');
  await command(a,'/projeler/'+f.project+'/build/yeni/',{platform:'web',version_label:f.code,
    build_number:f.number,url:'https://studio.example.invalid/build/'+f.code,notes:'Test sürümü'});
  const b='/buildler/'+id(a)+'/';
  await command(a,b+'yayin/yeni/',{name:f.code});
  const release='/yayinlar/'+id(a)+'/';
  await command(a,release+'kontrol/',{title:'Açılış kontrolü',category:'technical',required:true});
  const check=await a.getByRole('link',{name:'Açılış kontrolü',exact:true}).getAttribute('href');
  await command(a,check,{state:'done',build_id:b.split('/')[2]});
  await command(a,release+'durum/',{state:'ready'});
  assert.match(await a.locator('main').innerText(),/Hazır/);
  await command(a,b+'hata/yeni/',{title:'Açılışta duruyor '+f.code,description:'Kayıt yüklenirken duruyor',steps:'Oyunu açın',
    expected:'Menü açılır',actual:'Menü görünmüyor',severity:'critical'});
  await command(a,release+'durum/',{state:'ready'},true);
  await visit(a,release);assert.match(await a.locator('main').innerText(),/Hazırlanıyor/);
  await picture(a,'yayin-kontrol-listesi','dark',1440);
  await visit(a,'/hatalar/?severity=critical&status=open&q='+f.code);
  assert.match(await a.locator('table').innerText(),/Kritik/);
  await picture(a,'hata-yonetimi','light',1440);
  await command(a,b+'oturum/yeni/',{name:f.code,objective:'Kontroller',instructions:'Sahneyi tamamlayın',opens_at:f.opens,closes_at:f.closes});
  const s='/test-oturumlari/'+id(a)+'/';
  await command(a,s+'soru/',{position:1,prompt:'Kontroller anlaşılır mı?',kind:'rating',required:true});
  await command(a,s+'davet/',{contact_id:f.contact});
  await command(a,s+'durum/',{status:'open'});
  await visit(t,'/testci/?q='+f.code);
  const play=await t.getByRole('link',{name:f.code,exact:true}).getAttribute('href');
  await command(t,play+'katil/',{consent:true});
  assert.equal(await t.getByRole('link',{name:'Test build’ini aç'}).count(),1);
  const answer=await t.getByRole('link',{name:'Kontroller anlaşılır mı?',exact:true}).getAttribute('href');
  await command(t,answer,{rating:3});await command(t,answer,{rating:4});
  await command(t,play+'deneyim/',{device_text:'Web',played_minutes:15,overall_comment:'Kontrolleri denedim.'});
  await picture(t,'testci-portali','dark',390);
  await command(t,play+'tamamla/');await command(a,s+'durum/',{status:'closed'});
  await visit(t,answer,403);await visit(t,'/testci/'+f.other+'/',404);
  await visit(t,'/maliyet/',403);await visit(a,'/projeler/'+f.foreign+'/qa-raporu/',404);
  assert.deepEqual(errors,[]);
  console.log('Chrome 1–3 geçti. Masaüstü ve mobil, açık ve koyu tema. Üç ekran görüntüsü.');
}
(async()=>{const browser=await chromium.launch({channel:'chrome',headless:true});
try{await run(browser);}finally{await browser.close();}
})().catch(e=>{console.error(e.message.split('Call log:')[0].slice(0,500));process.exitCode=1;});
