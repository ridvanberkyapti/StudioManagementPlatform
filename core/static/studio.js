const root=document.documentElement;
const read=k=>{try{return localStorage.getItem(k)}catch{return null}};
const save=(k,v)=>{try{localStorage.setItem(k,v)}catch{}};
const theme=document.querySelector('#theme'),system=matchMedia('(prefers-color-scheme: dark)');
const themeOrg=theme.dataset.org||'';
const validThemes=new Set([...theme.options].map(o=>o.value));
const savedTheme=(themeOrg&&read('piksel-theme:'+themeOrg))||read('piksel-theme')||'light';
theme.value=validThemes.has(savedTheme)?savedTheme:'light';
function apply(){if(theme.value==='magna_mater'||theme.value==='gda_tech'){root.dataset.bsTheme='dark';root.dataset.studioTheme=theme.value}else{delete root.dataset.studioTheme;root.dataset.bsTheme=theme.value==='system'?(system.matches?'dark':'light'):theme.value}}
apply();
theme.onchange=()=>{save(themeOrg?'piksel-theme:'+themeOrg:'piksel-theme',theme.value);if(theme.value==='light'||theme.value==='dark'||theme.value==='system')save('piksel-theme',theme.value);apply()};system.addEventListener('change',apply);
const reveal=document.querySelector('#reveal');
if(reveal)reveal.onclick=()=>{const p=document.querySelector('#password');p.type=p.type==='password'?'text':'password';reveal.setAttribute('aria-pressed',p.type==='text');reveal.setAttribute('aria-label',p.type==='text'?'Parolayı gizle':'Parolayı göster')};
const form=document.querySelector('.login-form');
if(form)form.onsubmit=()=>{const b=form.querySelector('.primary');b.disabled=true;b.textContent='Giriş yapılıyor…'};
const collapse=document.querySelector('#collapse'),mobile=matchMedia('(max-width:730px)');
if (collapse) {
  function syncNavigation() {
    root.classList.toggle('collapsed', !mobile.matches && read('piksel-nav') === 'small');
    if (!mobile.matches) root.classList.remove('mobile-open');
    collapse.setAttribute('aria-expanded', mobile.matches
      ? root.classList.contains('mobile-open') : !root.classList.contains('collapsed'));
  }

  collapse.onclick = () => {
    if (mobile.matches) root.classList.toggle('mobile-open');
    else save('piksel-nav', root.classList.contains('collapsed') ? 'wide' : 'small');
    syncNavigation();
  };
  syncNavigation();
  mobile.addEventListener('change', syncNavigation);
  document.querySelector('#sidebar nav').addEventListener('click', event => {
    const summary = event.target.closest('summary');
    if (summary && root.classList.contains('collapsed')) {
      event.preventDefault();
      save('piksel-nav', 'wide');
      syncNavigation();
      summary.parentElement.open = true;
      summary.scrollIntoView({block: 'nearest'});
    }
    if (event.target.closest('a')) {
      root.classList.remove('mobile-open');
      syncNavigation();
    }
  });
}
const canvas=document.querySelector('#world');
if(canvas)drawWorld(canvas);

// Pixel-art archipelago. Draw back-to-front on a low-resolution grid.
function drawWorld(canvas){
 canvas.width=360;canvas.height=470;canvas.style.imageRendering='pixelated';
 const g=canvas.getContext('2d');let seed=819;
 const rand=()=>((seed=(1664525*seed+1013904223)>>>0)/4294967296);
 const rect=(x,y,w,h,c)=>{g.fillStyle=c;g.fillRect(Math.round(x),Math.round(y),w,h)};
 const poly=(points,c)=>{g.fillStyle=c;g.beginPath();points.forEach(([x,y],i)=>i?g.lineTo(Math.round(x),Math.round(y)):g.moveTo(x,y));g.closePath();g.fill()};
 rect(0,0,360,470,'#24263e');
 for(let i=0;i<145;i++)rect(rand()*360,rand()*370,1,1,rand()<.5?'#57546c':'#41445b');
 for(let k=0;k<3;k++){let pts=[[0,410],[0,268-k*12]];for(let x=0;x<=375;x+=15)pts.push([x,245+k*29+Math.sin(x*.036+k)*19+rand()*19]);pts.push([375,470],[0,470]);poly(pts,['#35364f','#303149','#25283e'][k])}
 function block(x,y,w,d,h,top,left,right){poly([[x-w,y],[x,y+d],[x,y+d+h],[x-w,y+h]],left);poly([[x,y+d],[x+w,y],[x+w,y+h],[x,y+d+h]],right);poly([[x-w,y],[x,y-d],[x+w,y],[x,y+d]],top)}
 function tree(x,y,h){rect(x-1,y-8,3,9,'#5d4d50');for(let j=0;j<3;j++){let b=y-4-j*h*.21,w=h*(.28-j*.045);poly([[x,b-h*.55],[x-w,b],[x,b+2]],'#49685f');poly([[x,b-h*.55],[x,b+2],[x+w,b]],'#294c4d');rect(x-1,b-h*.54,2,3,'#94aa81')}}
 let tiles=[];
 for(let a=-10;a<10;a++)for(let b=-8;b<9;b++){let r=Math.min(((a+3)/5.8)**2+((b-1)/4.4)**2,((a-5)/3.9)**2+((b+4)/3.0)**2);if(r<1+(rand()-.5)*.18){let x=175+(a-b)*9,y=235+(a+b)*4,h=9+Math.floor((1-r)*17+rand()*7);tiles.push({x,y,h,a,b})}}
 tiles.sort((a,b)=>a.y-b.y);for(const t of tiles){block(t.x,t.y,9,4,t.h,['#899877','#93a580','#829878','#9ba383'][Math.floor(rand()*4)],'#58546b','#434358');rect(t.x-7,t.y+6,3,3,'#797181')}
 for(let i=0;i<11;i++){let x=193+i*4,y=220-i*.4;rect(x,y,4,4,'#be9977');if(i%3===0)rect(x,y-4,1,5,'#877869')}
 for(const t of tiles){if(t.b>1&&rand()<.32||t.a<0&&t.b<1&&rand()<.24)tree(t.x,t.y,13+rand()*15)}
 let x=238,y=232;block(x,y,13,6,6,'#b0aaae','#837f90','#66657d');block(x,y-27,10,5,28,'#d4c6bf','#b5a6a8','#827e94');rect(x-7,y-19,3,5,'#45445a');rect(x+3,y-16,3,7,'#444458');block(x,y-30,13,6,5,'#c4b7bf','#96879e','#7e7893');poly([[x-14,y-30],[x,y-51],[x,y-24]],'#bba3d8');poly([[x,y-51],[x+14,y-30],[x,y-24]],'#8e76bc');rect(x,y-60,1,11,'#cabfc9');poly([[x+1,y-60],[x+11,y-58],[x+1,y-55]],'#d39b71');
 for(let i=0;i<7;i++){let x=125+i;rect(x,251+(i>>1),1,23+rand()*9,['#75a5b6','#a2c2cb','#8db7bd'][i%3])}
}
