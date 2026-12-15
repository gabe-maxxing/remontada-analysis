const {chromium}=require('playwright'),fs=require('fs'),http=require('http'),path=require('path');
const root=path.resolve(__dirname,'../../web');
// Serve the local static build, including a full-file HTTP 200 media response.
const server=http.createServer((req,res)=>{
 let f=path.join(root,new URL(req.url,'http://127.0.0.1').pathname);
 if(f.endsWith('/'))f+='index.html';
 if(!f.startsWith(root+path.sep)||!fs.existsSync(f)||!fs.statSync(f).isFile()){res.writeHead(404);res.end();return}
 let t={'avif':'image/avif','webp':'image/webp','png':'image/png','html':'text/html','jpg':'image/jpeg','mp3':'audio/mpeg','mp4':'video/mp4','svg':'image/svg+xml','xml':'application/xml','txt':'text/plain'}[f.split('.').pop()];
 let headers={'content-type':t||'application/octet-stream','content-length':fs.statSync(f).size,'Cache-Control':'no-store'};
 for(let h of fs.readFileSync(root+'/_headers','utf8').split('\n'))if(h.trim().startsWith('Content-Security-Policy:'))headers['Content-Security-Policy']=h.split(': ').slice(1).join(': ');
 res.writeHead(200,headers);fs.createReadStream(f).pipe(res)
});
(async()=>{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 let base='http://127.0.0.1:'+server.address().port;
 let browser=await chromium.launch({executablePath:process.env.CHROMIUM || undefined,headless:true,args:['--disable-dev-shm-usage']});
const assert=require('node:assert/strict');
let errors=[];
try{
 const page=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:2});
 page.setDefaultTimeout(10000);page.on('pageerror',e=>{if(!errors.length)console.log(e.stack);errors.push(String(e))});
 let requests=[];page.on('request',req=>requests.push(req.url().replace(base,'')));
 await page.goto(base+'/');
 let keys=await page.locator('#setting option').evaluateAll(options=>options.map(o=>o.value));
 for(let id of ['orbit','profile','layers','orbit']){
  await page.locator('#'+id).click();
  if(id!=='profile'){
   await page.locator('#mesh').evaluate(i=>i.decode());
   assert.match(await page.locator('#mesh').evaluate(i=>i.currentSrc),new RegExp(id+'-680.avif$'))
  }
  for(const key of keys){
    await page.selectOption('#setting',key);
    assert.equal(await page.locator('#matrix tr').count(),11);
    assert.equal(await page.locator('#compare em').count(),8);
    assert.doesNotMatch(await page.locator('#matrix').innerText(),/NaN|undefined|[+-]0\.00(?!\d)/);
  }
 }
 console.log('Settings, chart data and dynamic images passed',requests);
 await page.evaluate(()=>window.scrollTo(0,0));await page.waitForTimeout(170);
 const state=()=>page.locator('#scene').evaluate(el=>el.getAnimations()[0].playState);
 const act=async()=>{let b=await page.locator('#view').boundingBox();await page.mouse.move(b.x+100,b.y+100);await page.mouse.down();await page.mouse.move(b.x+155,b.y+100,{steps:4});assert.equal(await state(),'paused');await page.mouse.up()};
 await act();assert.equal(await state(),'running');
 await page.locator('#view').click();assert.equal(await state(),'running');
 await page.locator('#play').click();await act();assert.equal(await state(),'paused');
 await page.locator('#view').focus();
 const time=()=>page.locator('#scene').evaluate(el=>el.getAnimations()[0].currentTime);
 let t=await time();await page.keyboard.press('ArrowRight');assert(Math.abs(await time()-t)>100);
 await page.keyboard.press('Space');assert.equal(await state(),'running');
 await page.evaluate(()=>window.scrollTo(0,document.documentElement.scrollHeight));await page.waitForTimeout(200);
 assert.equal(await state(),'paused');
 console.log('Mouse drag, pause, keyboard and offscreen passed');
 await page.locator('#ranking button').first().click();
 assert.equal(await page.evaluate(()=>document.activeElement.id),'setting');
 await page.goto(base+'/para-leo/');
 await page.waitForTimeout(160);
 assert(!requests.some(r=>r.endsWith('mp3')||r.endsWith('antes-del-gol.png')));
 await page.locator('#seek').evaluate(x=>{x.value=13;x.dispatchEvent(new Event('input'))});
 await page.waitForFunction(()=>Math.abs(document.getElementById('song').currentTime-13)<.1&&document.getElementById('song').readyState>0);
 await page.click('#play');await page.waitForFunction(()=>document.getElementById('song').currentTime>13.3);
 await page.click('#b');await page.locator('#back').evaluate(img=>img.decode());
 assert(await page.locator('#song').evaluate(e=>e.paused));
 assert.match(await page.getAttribute('#download','href'),/antes-del-gol.png$/);
 await page.click('#a');await page.click('#play');
 await page.locator('#song').evaluate(x=>{x.currentTime=x.duration-.3});
 await page.waitForFunction(()=>document.getElementById('song').ended);
 assert.equal(await page.innerText('#time'),'0:41 / 0:41');assert.equal(await page.innerText('#name'),'Gracias, Leo');
 await page.click('#play');await page.waitForFunction(()=>document.getElementById('song').currentTime>0&&!document.getElementById('song').ended);
 console.log('Audio seek before playback, B side, end time and replay passed');
 await page.goto(base+'/compound/');
 assert(!requests.some(r=>r.endsWith('.mp4')));
 await page.locator('video').evaluate(v=>v.play());
 await page.waitForFunction(()=>document.querySelector('video').currentTime>.15);
 await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{value:undefined}));
 await page.click('#copy');
 await page.waitForFunction(()=>document.querySelector('#response').textContent.includes('selected'));
 assert(await page.locator('#prompt').evaluate(p=>p.selectionEnd-p.selectionStart===p.value.length));
 console.log('Video and copy fallback passed');
 await page.goto(base+'/ids/');
 const m=await page.evaluate(()=>{
 let x=document.getElementById('coverage').firstChild,r=document.getElementById('frame');
 for(let i=0;i<60;i++){r.value=i;r.dispatchEvent(new Event('input'))}
 return [x===document.getElementById('coverage').firstChild,document.getElementById('frameNumber').value]
 });
 assert.deepEqual(m,[true,'59']);
 await page.click('#example');assert.equal(await page.locator('#pairKey').isVisible(),true);assert(await page.locator('#coverage rect').count()>0);console.log('ID timeline and pair controls passed');
 await page.addInitScript(()=>{Element.prototype.animate=undefined;MediaQueryList.prototype.addEventListener=undefined});
 await page.goto(base+'/');assert.equal(await page.locator('#matrix tr').count(),11);
 await page.click('#profile');assert.equal(await page.locator('#compare em').count(),8);
 for(const route of ['/','/ids/','/para-leo/','/compound/']){
   await page.goto(base+route);
   for(const width of [320,360,390,768,851,1024,1440]){
     await page.setViewportSize({width,height:844});
     assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),route+' horizontal overflow at '+width);
   }
 }
 assert.deepEqual(errors,[]);console.log('Legacy browser fallback passed')
}finally{await browser.close();server.close()}
})().catch(err=>{console.error(err);process.exit(1)});
