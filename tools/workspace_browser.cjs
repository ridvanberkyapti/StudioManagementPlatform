const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

module.exports = function workspaceBrowser({origin, out, accounts, cookie}) {
  fs.mkdirSync(out,{recursive:true});
  const errors = [];
  const id = p => new URL(p.url()).pathname.split('/').filter(Boolean).at(-1);
  async function visit(p,url,status=200) {
    const r=await p.goto(origin+url);
    assert.equal(r.status(),status,url);
  }
  async function login(browser,role) {
    const ctx=await browser.newContext({viewport:{width:1440,height:950},reducedMotion:'reduce'});
    const p=await ctx.newPage();
    p.on('pageerror',e=>errors.push(e.name));
    await visit(p,'/');
    assert((await ctx.cookies()).some(c=>c.name===cookie));
    await p.fill('#email',accounts[role][0]);await p.fill('#password',accounts[role][1]);
    await p.locator('.login-form .primary').click();await p.waitForURL('**/panel/');
    return p;
  }
  async function command(p,url,fields={},invalid=false) {
    await visit(p,url);
    const form=p.locator('form.work-form');
    for(const [name,value] of Object.entries(fields)) {
      const el=form.locator('[name="'+name+'"]');
      if(typeof value==='boolean') await el.setChecked(value);
      else if(await el.evaluate(e=>e.tagName==='SELECT')) await el.selectOption(String(value));
      else await el.fill(String(value));
    }
    const modal=await form.getAttribute('data-confirm');
    const response=p.waitForResponse(r=>r.url()===origin+url&&r.request().method()==='POST');
    await form.locator('button[type=submit]').click();
    if(modal) await p.locator('#confirmation[open] [data-accept]').click();
    const r=await response;
    if(invalid) {
      assert.equal(r.status(),200);await form.locator('.errorlist').first().waitFor();return;
    }
    assert.equal(r.status(),302,url+' '+(await form.locator('.errorlist').allTextContents()).join(' '));
    await p.waitForURL(new URL(r.headers().location,origin).href);
  }
  async function picture(p,name,theme,width) {
    await p.setViewportSize({width,height:width<400?844:950});await p.selectOption('#theme',theme);
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await p.screenshot({path:path.join(out,name+'.png'),animations:'disabled'});
  }
  return {errors,id,visit,login,command,picture};
};
