import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,mkdtemp,rm} from 'node:fs/promises';
import {spawn} from 'node:child_process';
import {resolve,extname,join} from 'node:path';
import {tmpdir} from 'node:os';
import {once} from 'node:events';

const root=process.cwd(), profile=await mkdtemp(join(tmpdir(),'omega-chat-test-'));
const chrome=process.env.CHROME_PATH || (process.platform==='darwin'?'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome':'/usr/bin/chromium');
const types={'.html':'text/html; charset=utf-8','.js':'application/javascript','.css':'text/css','.svg':'image/svg+xml','.webmanifest':'application/manifest+json'};
const server=createServer(async(req,res)=>{
  try {
    const pathname=decodeURIComponent(new URL(req.url,'http://localhost').pathname);
    const file=resolve(root,'.'+(pathname.endsWith('/')?pathname+'index.html':pathname));
    if(!file.startsWith(root+'/'))throw Error('invalid path');
    const data=await readFile(file);
    res.writeHead(200,{'Content-Type':types[extname(file)]||'application/octet-stream'});res.end(data);
  }catch{res.writeHead(404);res.end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const base='http://127.0.0.1:'+server.address().port;
const child=spawn(chrome,['--headless','--no-sandbox','--disable-gpu','--disable-extensions','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{stdio:'ignore'});
let ws;
const pause=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn,description,timeout=15000){const end=Date.now()+timeout;while(Date.now()<end){try{const result=await fn();if(result)return result;}catch{}await pause(100);}throw Error('Timeout: '+description);}
try{
  const port=await until(async()=>Number((await readFile(join(profile,'DevToolsActivePort'),'utf8')).split('\n')[0]),'Chrome debugging port');
  const targets=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
  ws=new WebSocket(targets.find(t=>t.type==='page').webSocketDebuggerUrl);
  await once(ws,'open');
  let id=0;const waiting=new Map();
  ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(!waiting.has(m.id))return;const {resolve,reject}=waiting.get(m.id);waiting.delete(m.id);m.error?reject(Error(m.error.message)):resolve(m.result);});
  const cdp=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;waiting.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));});
  const evaluate=async(expression)=>{const r=await cdp('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.text);return r.result.value;};
  await cdp('Page.enable');await cdp('Network.enable');await cdp('Network.setBlockedURLs',{urls:['https://*']});
  await cdp('Page.addScriptToEvaluateOnNewDocument',{source:`
    window.__omegaTestCalls=0;window.__omegaTestStatus=200;window.__psiTestCalls=0;window.__psiTestStatus=200;
    const originalFetch=window.fetch.bind(window);
    window.fetch=async (url,opts)=>{
      if(String(url)==='https://rpcnode.omegadn.ir/omega/chat'){
        window.__omegaTestCalls++;
        window.__omegaTestPayload=JSON.parse(opts.body);
        return new Response(JSON.stringify(window.__omegaTestStatus===200?{reply:'TEST RESPONSE'}:{message:'busy'}),{status:window.__omegaTestStatus,headers:{'Content-Type':'application/json'}});
      }
      if(String(url)==='https://rpcnode.omegadn.ir/psi/register'){
        window.__psiTestCalls++;
        window.__psiPayload=JSON.parse(opts.body);
        return new Response(JSON.stringify(window.__psiTestStatus===200?{ok:true,status:'registered'}:{ok:false}),{status:window.__psiTestStatus,headers:{'Content-Type':'application/json'}});
      }
      return originalFetch(url,opts);
    };
  `});
  const shadow="document.querySelector('omega-agent-chat')?.shadowRoot";
  async function go(path){await cdp('Page.navigate',{url:base+path});await until(()=>evaluate("location.pathname==="+JSON.stringify(path)+" && !!window.OmegaChat && !!"+shadow),'widget '+path);}

  const state=()=>evaluate("({lang:document.documentElement.lang,dir:document.documentElement.dir,title:document.title,heading:document.querySelector('h1').textContent,submit:document.querySelector('#submit').textContent,chat:"+shadow+".querySelector('.foot button').textContent,panelDir:"+shadow+".querySelector('.panel').dir,selector:document.querySelector('[data-locale-picker]').value})");
  const change=lang=>evaluate("(()=>{const e=document.querySelector('[data-locale-picker]');e.value="+JSON.stringify(lang)+";e.dispatchEvent(new Event('change',{bubbles:true}));})()");
  await go('/psi/');
  assert.deepEqual(await state(),{lang:'fa',dir:'rtl',title:'امگا سای | در حال توسعه',heading:'در حال شکل‌گیری',submit:'ثبت درخواست',chat:'ارسال',panelDir:'rtl',selector:'fa'});
  await evaluate("document.querySelector('#fullName').value='Test Person';document.querySelector('#contact').value='test@example.invalid';document.querySelector('#interest').value='collaboration';document.querySelector('#note').value='draft';document.querySelector('#consent').checked=true;");
  await change('en');
  assert.deepEqual(await state(),{lang:'en',dir:'ltr',title:'Omega Psi | Coming soon',heading:'Taking shape',submit:'Submit request',chat:'Send',panelDir:'ltr',selector:'en'});
  await change('ar');
  assert.deepEqual(await state(),{lang:'ar',dir:'rtl',title:'أوميغا ساي | قيد التطوير',heading:'قيد التشكيل',submit:'إرسال الطلب',chat:'إرسال',panelDir:'rtl',selector:'ar'});
  assert.equal(await evaluate("document.querySelector('#fullName').value"),'Test Person');
  assert.equal(await evaluate("document.querySelector('#interest').value"),'collaboration');
  assert.equal(await evaluate("document.querySelector('#note').value"),'draft');
  assert.equal(await evaluate("document.querySelector('#consent').checked"),true);
  await evaluate("window.__psiTestStatus=503;document.querySelector('#beta-form').requestSubmit()");
  await until(()=>evaluate("document.querySelector('#status').classList.contains('error')"),'form error');
  assert.match(await evaluate("document.querySelector('#status').textContent"),/تعذر تأكيد/);
  await change('en');
  assert.match(await evaluate("document.querySelector('#status').textContent"),/could not be confirmed/);
  assert.equal(await evaluate("window.__psiTestCalls"),1);
  assert.equal(await evaluate("window.__psiPayload.interest"),'collaboration');
  await evaluate("window.__psiTestStatus=200;document.querySelector('#beta-form').requestSubmit()");
  await until(()=>evaluate("document.querySelector('#status').classList.contains('success')"),'form success');
  assert.match(await evaluate("document.querySelector('#status').textContent"),/received/);
  await change('fa');
  assert.match(await evaluate("document.querySelector('#status').textContent"),/ثبت شد/);
  await evaluate("document.querySelector('#beta-form').requestSubmit()");
  assert.match(await evaluate("document.querySelector('#fullName').validationMessage"),/تکمیل/);
  assert.equal(await evaluate('window.__psiTestCalls'),2);
  await evaluate("window.__omegaTestStatus=503;window.OmegaChat.submit('TEST DRAFT')");
  assert.match(await evaluate(shadow+".querySelector('.status').textContent"),/503/);
  await change('ar');
  assert.match(await evaluate(shadow+".querySelector('.status').textContent"),/الخدمة مشغولة/);
  assert.equal(await evaluate(shadow+".querySelector('input').value"),'TEST DRAFT');
  await go('/psi/');
  assert.equal((await state()).lang,'ar');
  assert.equal(await evaluate(shadow+".querySelector('input').value"),'TEST DRAFT');
  for(const width of [320,390,1366]){
    await cdp('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<500});
    for(const lang of ['fa','en','ar']){
      await change(lang);
      await pause(80);
      assert.equal(await evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth+1 && window.innerWidth <= "+width+"+1"),true,lang+' overflow at '+width);
    }
    console.log('PASS responsive all languages',width);
  }
  await evaluate("localStorage.setItem('omega.locale.v1','invalid')");
  await go('/psi/');
  assert.equal((await state()).lang,'fa');
  await go('/pi/');
  assert.equal(await evaluate("typeof window.OmegaLocale"),'object');
  assert.equal(await evaluate(shadow+".querySelector('.foot button').textContent"),'ارسال');
  console.log('PASS Persian default, language switch/persistence, form draft, translated validation and success/error, chat draft and busy status, shared locale across pages');
  console.log('No real registration/chat requests sent.');
}finally{ws?.close();child.kill();await Promise.race([once(child,'exit'),pause(3000)]);server.close();await rm(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});}
