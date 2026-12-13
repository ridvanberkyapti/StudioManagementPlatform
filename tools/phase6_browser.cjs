// Use the machine's Chrome with a fresh local profile supplied by the Python harness.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const input = JSON.parse(fs.readFileSync(0,'utf8'));
const origin = 'http://127.0.0.1:'+Number(input.port);
let stage='Chrome başlatma';
const delay = ms => new Promise(resolve => setTimeout(resolve,ms));
async function until(fn) {
  for(let i=0;i<160;i++){const v=await fn();if(v)return v;await delay(50);}
  throw Error(stage+': Chrome durum geçişi zaman aşımı');
}
async function run() {
  const chrome = spawn(path.join(process.env.ProgramFiles,'Google','Chrome','Application','chrome.exe'),
    ['--headless','--no-first-run','--disable-sync','--disable-extensions','--disable-background-networking',
     '--remote-debugging-port=0','--remote-debugging-address=127.0.0.1','--user-data-dir='+input.profile,'about:blank'],
    {windowsHide:true,stdio:'ignore'});
  let ws;
  try {
    const marker=path.join(input.profile,'DevToolsActivePort');
    const port=await until(()=>fs.existsSync(marker)&&fs.readFileSync(marker,'utf8').split('\n')[0]);
    const target=(await (await fetch('http://127.0.0.1:'+port+'/json/list')).json()).find(t=>t.type==='page');
    ws=new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
    let seq=0,posts=0;
    const pending=new Map();
    ws.onmessage=e=>{
      const m=JSON.parse(e.data);
      if(m.id && pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id);}
      if(m.method==='Network.requestWillBeSent' && m.params.request.method==='POST') posts++;
    };
    async function send(method,params={}) {
      const id=++seq;const complete=new Promise(resolve=>pending.set(id,resolve));
      ws.send(JSON.stringify({id,method,params}));const r=await complete;
      if(r.error)throw Error(method+' başarısız');return r.result;
    }
    async function expr(expression) {
      const v=await send('Runtime.evaluate',{expression,returnByValue:true});
      if(v.exceptionDetails)throw Error('Chrome DOM kontrolü başarısız');
      return v.result.value;
    }
    async function visit(route) {
      stage=route.split('?')[0];
      await send('Page.navigate',{url:origin+route});
      await until(()=>expr('location.pathname==='+JSON.stringify(route.split('?')[0])+' && document.readyState==="complete"'));
    }
    await send('Network.enable');
    await visit('/hesap/etkinlestir/');
    assert.equal(await expr('document.querySelectorAll("input:required").length'),2);
    assert.equal(await expr('Array.from(document.querySelectorAll("input:required")).every(e=>e.labels[0].textContent.includes("*"))'),true);
    await send('Network.setCookie',{name:input.cookie,value:input.value,url:origin,httpOnly:true});
    for(const [width,theme] of [[1440,'light'],[390,'dark']]){
      await send('Emulation.setDeviceMetricsOverride',{width,height:850,deviceScaleFactor:1,mobile:false});
      await visit('/ayarlar/profil/');
      await expr("localStorage.setItem('piksel-theme','"+theme+"')");
      await send('Page.reload',{ignoreCache:true});
      await until(()=>expr('document.readyState==="complete" && document.documentElement.dataset.bsTheme==="'+theme+'"'));
      assert.equal(await expr('document.documentElement.scrollWidth<=innerWidth && !!document.querySelector("form.work-form button[type=submit]")'),true);
    }
    await visit(input.state);
    stage='Proje durumu onay penceresi';
    await expr('const stateSelect=document.querySelector("select[name=state]");stateSelect.value=[...stateSelect.options].find(o=>o.value).value');
    await expr('document.querySelector("form.work-form button[type=submit]").click()');
    await until(()=>expr('!!document.querySelector("#confirmation[open]")'));
    await expr('document.querySelector("#confirmation [data-cancel]").click()');
    assert.equal(await expr('document.querySelector("#confirmation").open'),false);
    await visit('/projeler/?q=empty-phase6b');
    assert.equal(await expr("document.body.innerText.includes('Bu seçimle eşleşen kayıt yok.')"),true);
    await visit(input.asset+'?sort=-created_at&page_size=1');
    assert.equal(await expr("document.querySelector('tbody').innerText.includes('İkinci')"),true);
    await visit(input.asset+'?sort=-created_at&page_size=1&page=2');
    assert.equal(await expr("document.querySelector('tbody').innerText.includes('Birinci')"),true);
    await visit(input.party+'?action=crm.party_edit');
    assert.equal(await expr("document.body.innerText.includes('Bu seçimle eşleşen kayıt yok.')"),true);
    assert.equal(posts,0);
    console.log('PASS Chrome: activation fields, desktop/light, mobile/dark, profile, empty filter, modal cancel with zero POST');
    await send('Browser.close').catch(()=>{});
  } finally { if(ws)ws.close();chrome.kill(); }
}
run().catch(e=>{console.error(e.message);process.exitCode=1;});
