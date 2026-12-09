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
const child=spawn(chrome,['--headless','--disable-gpu','--disable-extensions','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{stdio:'ignore'});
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
      return originalFetch(url,opts);
    };
  `});
  const shadow="document.querySelector('omega-agent-chat')?.shadowRoot";
  async function go(path){await cdp('Page.navigate',{url:base+path});await until(()=>evaluate("location.pathname==="+JSON.stringify(path)+" && !!window.OmegaChat && !!"+shadow),'widget '+path);}
  const visible=()=>evaluate('!'+shadow+".querySelector('.panel').hidden");
  const chatText=()=>evaluate(shadow+".querySelector('.log').textContent");
  await go('/');
  await evaluate("document.querySelector('.core').click()");
  assert.equal(await visible(),true);
  await evaluate("window.OmegaChat.submit('TEST QUESTION')");
  assert.match(await chatText(),/TEST QUESTIONTEST RESPONSE/);
  for(const path of ['/phi/','/pi/','/tau/','/psi/','/operations/','/commander/','/theta/','/xi/','/delta/','/iota/','/']){
    await go(path);
    assert.equal(await visible(),true);
    assert.match(await chatText(),/TEST QUESTIONTEST RESPONSE/);
    assert.equal(await evaluate("document.querySelectorAll('omega-agent-chat').length"),1);
    assert.equal(await evaluate("window.__omegaTestCalls"),0);
    console.log('PASS retained chat and open state',path);
  }
  await evaluate("window.__omegaTestStatus=503;window.OmegaChat.submit('BUSY TEST')");
  assert.match(await evaluate(shadow+".querySelector('.status').textContent"),/503/);
  assert.equal(await evaluate(shadow+".querySelector('input').value"),'BUSY TEST');
  assert.equal(await evaluate('window.__omegaTestCalls'),1);
  await go('/pi/');
  assert.equal(await evaluate(shadow+".querySelector('input').value"),'BUSY TEST');
  assert.equal(await evaluate('window.__omegaTestCalls'),0);
  await evaluate("window.OmegaChat.close()");
  await go('/tau/');assert.equal(await visible(),false);
  for(const path of ['/operations/','/commander/','/theta/','/xi/','/delta/','/iota/']){
    await go(path);assert.equal(await visible(),false);
    assert.equal(await evaluate("!"+shadow+".querySelector('.launch').hidden"),true);
    assert.equal(await evaluate(shadow+".querySelector('.launch img').complete && "+shadow+".querySelector('.launch img').naturalWidth>0"),true);
    assert.match(await chatText(),/TEST QUESTIONTEST RESPONSE/);
    assert.equal(await evaluate(shadow+".querySelector('input').value"),'BUSY TEST');
    assert.equal(await evaluate('window.__omegaTestCalls'),0);
    console.log('PASS closed launcher and draft retained',path);
  }
  await evaluate("window.OmegaChat.open()");
  await evaluate("window.OmegaChat.clear()");
  assert.equal(await chatText(),'');
  await go('/psi/');assert.equal(await chatText(),'');
  console.log('PASS busy response preserves draft, no auto-resend, close/open, clear across pages');
  console.log('All browser tests passed against mocked API; no live request sent.');
}finally{ws?.close();child.kill();await Promise.race([once(child,'exit'),pause(3000)]);server.close();await rm(profile,{recursive:true,force:true,maxRetries:5,retryDelay:100});}
