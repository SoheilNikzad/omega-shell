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
    window.__omegaTestCalls=0;window.__omegaTestStatus=200;
    const originalFetch=window.fetch.bind(window);
    window.fetch=async (url,opts)=>{
      if(String(url)==='https://rpcnode.omegadn.ir/omega/chat'){
        window.__omegaTestCalls++;
        window.__omegaTestPayload=JSON.parse(opts.body);
        return new Response(JSON.stringify(window.__omegaTestStatus===200?{reply:'TEST RESPONSE'}:{message:'busy'}),{status:window.__omegaTestStatus,headers:{'Content-Type':'application/json'}});
      }
      if(String(url).startsWith('https://rpcnode.omegadn.ir/main/evm/')){
        const req=JSON.parse(opts.body);
        const chain=Number(String(url).split('/').at(-1));
        const values={eth_chainId:'0x'+chain.toString(16),eth_blockNumber:'0x1234',eth_getBalance:'0xf4240',eth_call:'0x'+'1e8480'.padStart(64,'0')};
        return new Response(JSON.stringify({jsonrpc:'2.0',id:req.id,result:values[req.method]??null}),{status:200,headers:{'Content-Type':'application/json'}});
      }
      if(String(url).startsWith('https://rpcnode.omegadn.ir/main/native/')){
        const req=JSON.parse(opts.body),network=String(url).split('/').at(-1);
        const asset=window.OmegaTokenRegistry.assets.find(x=>x.network===network);
        const result=req.method==='getNetworkStatus'?{network,height:12345,height_type:'test height'}:{network,address:req.params[0],raw:'2000000',decimals:asset.decimals,asset:asset.variant,contract:asset.contract};
        return new Response(JSON.stringify({jsonrpc:'2.0',id:req.id,result}),{status:200,headers:{'Content-Type':'application/json'}});
      }
      return originalFetch(url,opts);
    };
  `});
  const shadow="document.querySelector('omega-agent-chat')?.shadowRoot";
  async function go(path){await cdp('Page.navigate',{url:base+path});await until(()=>evaluate("location.pathname==="+JSON.stringify(path)+" && !!window.OmegaChat && !!"+shadow),'widget '+path);}

  const lang=()=>evaluate("document.documentElement.lang");
  const dir=()=>evaluate("document.documentElement.dir");
  const set=code=>evaluate("OmegaLocale.set("+JSON.stringify(code)+")");
  const chat=()=>evaluate(shadow+".querySelector('.foot button').textContent");
  const text=()=>evaluate("document.body.innerText");
  const root=()=>evaluate("document.querySelector('#root')?.innerText || ''");
  const ready=async(path)=>{await go(path);await until(()=>evaluate("!!window.OmegaLocale && document.documentElement.hasAttribute('data-omega-i18n')"),'locale '+path);if(path==='/phi/'||path==='/tau/')await until(()=>evaluate("document.querySelector('#root').innerText.length>100"),'app '+path);};
  await ready('/');
  assert.equal(await lang(),'fa');assert.equal(await dir(),'rtl');assert.equal(await chat(),'ارسال');
  for(const [code,label] of [['fa','تحلیل زنجیره'],['en','CHAIN ANALYTICS'],['ar','تحليل السلسلة']]){
    await set(code);assert.equal(await evaluate("document.querySelector('.psi small').textContent"),label);
    assert.equal(await dir(),code==='en'?'ltr':'rtl');
  }
  await ready('/pi/');assert.equal(await lang(),'ar');assert.match(await text(),/استكشف البلوكشين/);
  await set('en');assert.equal(await evaluate("document.querySelector('h1').textContent"),'Explore the chain.');
  await evaluate("document.querySelector('#test').click()");
  await until(()=>evaluate("!document.querySelector('#result').hidden"),'RPC result');
  assert.match(await text(),/Latest block height/);assert.match(await text(),/4660/);
  const raw=await evaluate("document.querySelector('#raw').textContent");
  await set('fa');assert.match(await text(),/ارتفاع آخرین بلوک/);assert.equal(await evaluate("document.querySelector('#raw').textContent"),raw);
  await set('ar');assert.match(await text(),/ارتفاع أحدث كتلة/);assert.equal(await evaluate("document.querySelector('#raw').textContent"),raw);
  assert.equal(await evaluate("document.querySelector('#network').options.length"),12);
  await set('en');
  for(const id of ['1','56','137','42161','10','43114','solana','ton','aptos']){
    await evaluate("(()=>{const n=document.querySelector('#network');n.value="+JSON.stringify(id)+";n.dispatchEvent(new Event('change'));document.querySelector('#kind').value='token';document.querySelector('#query').value="+JSON.stringify(id==='solana'?'11111111111111111111111111111111':id==='ton'?'EQCxE6mUtQJKFnGfaROTKOt1lZbDiiX1kCixRv7Nw2Id_sDs':id==='aptos'?'0x1':'0x0000000000000000000000000000000000000001')+";document.querySelector('#searchForm').requestSubmit()})()");
    await until(()=>evaluate("!document.querySelector('#result').hidden && !document.querySelector('#loading').hidden===false"),'token '+id);
    assert.match(await evaluate("document.querySelector('#fields').innerText"),/Tether balance/);
    if(['solana','ton','aptos'].includes(id))assert.equal(await evaluate("document.querySelector('#method').options.length"),3);
  }
  await set('ar');
  console.log('PASS root, Pi mocked RPC, new networks, token lookup and dynamic locale');
  await ready('/phi/');assert.equal(await lang(),'ar');
  await until(async()=> (await root()).includes('الرئيسية'),'Phi Arabic');
  console.log('Phi Arabic sample:',(await root()).slice(0,350));
  await set('en');await until(async()=> (await root()).includes('Home'),'Phi English');
  assert.match(await root(),/Cash and bank balances/);
  for(const label of ['Assets','Vouchers','Reports','Settings','Home']){
    await evaluate("(()=>{const b=[...document.querySelectorAll('#root button')].find(x=>x.innerText.trim()==="+JSON.stringify(label)+");if(!b)throw Error('Missing button');b.click()})()");
    await pause(120);
    console.log('Phi tab',label,(await root()).slice(0,200));
  }
  await set('fa');await until(async()=> (await root()).includes('خانه'),'Phi Persian');
  await set('en');await until(async()=> (await root()).includes('Home'),'Phi English recheck');
  await ready('/tau/');assert.equal(await lang(),'en');assert.equal(await dir(),'ltr');
  console.log('Tau English:',(await root()).slice(0,600));
  await set('ar');await pause(300);
  console.log('Tau Arabic:',(await root()).slice(0,600));
  assert.equal(await lang(),'ar');assert.equal(await dir(),'rtl');assert.match(await root(),/[؀-ۿ]/);
  console.log('Tau buttons',await evaluate("[...document.querySelectorAll('#root button')].slice(0,12).map(b=>({text:b.innerText,title:b.title,aria:b.getAttribute('aria-label')}))"));
  await evaluate("(()=>{const b=[...document.querySelectorAll('#root button')].find(x=>x.innerText.trim()==='AR');if(!b)throw Error('Missing native language button');b.click()})()");
  await evaluate("(()=>{const b=[...document.querySelectorAll('#root button')].find(x=>x.innerText.trim()==='فارسی');if(!b)throw Error('Missing Persian option');b.click()})()");
  await until(async()=> (await lang())==='fa','Tau native picker');
  assert.equal(await evaluate("localStorage.getItem('omega.locale.v1')"),'fa');
  await ready('/psi/');assert.equal(await lang(),'fa');assert.match(await text(),/در حال شکل‌گیری/);
  await set('en');await ready('/');assert.equal(await lang(),'en');
  for(const path of ['/','/pi/','/psi/','/phi/','/tau/']){
    await ready(path);
    for(const width of [390,1366]){
      await cdp('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<500});
      for(const code of ['fa','en','ar']){
        await set(code);await pause(120);
        const size=await evaluate("({width:window.innerWidth,client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth})");
        assert.ok(size.scroll<=size.client+1 && size.width<=width+1,path+' '+code+' '+width+' '+JSON.stringify(size));
      }
    }
    console.log('PASS responsive',path);
  }
  console.log('PASS all five routes and shared locale persistence; mock RPC only, no financial actions.');
}finally{ws?.close();child.kill();await Promise.race([once(child,'exit'),pause(3000)]);server.close();await rm(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});}
