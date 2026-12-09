/* OmegaShell shared chat. Same-tab, same-origin session only. */
(() => {
  'use strict';
  if (document.querySelector('omega-agent-chat')) return;
  const locale = document.documentElement.hasAttribute('data-omega-i18n') ? window.OmegaLocale : null;
  const chatDictionary = {"fa":{"open":"باز کردن دستیار امگا","dialog":"گفتگو با امگا","agent":"دستیار امگا","reset":"گفتگوی جدید","close":"بستن گفتگو","write":"پیام به امگا","placeholder":"از امگا بپرسید…","send":"ارسال","caption":"دستیار عمومی هوش مصنوعی. اطلاعات شخصی یا مالی را وارد نکنید. تاریخچه در همین تب می‌ماند؛ عبارت جست‌وجوی وب به سرویس جست‌وجو ارسال می‌شود.","interrupted":"پیام قبلی هنگام جابه‌جایی قطع شد. برای جلوگیری از ارسال تکراری، خودکار دوباره ارسال نمی‌شود.","working":"امگا در حال پاسخ‌گویی است…","busy":"سرویس مشغول است (HTTP {code}). پیام محفوظ است؛ پس از آزاد شدن سرویس دوباره ارسال کن.","invalid":"پاسخ معتبر دریافت نشد (HTTP {code}).","timeout":"زمان انتظار پایان یافت؛ ممکن است پردازش سرور هنوز ادامه داشته باشد. پیام دوباره ارسال نشده است.","network":"ارتباط مرورگر با API ناموفق بود (شبکه یا CORS). پیام محفوظ است.","failure":"ارتباط ناموفق بود."},"en":{"open":"Open Omega Agent","dialog":"Chat with Omega","agent":"Omega Agent","reset":"New chat","close":"Close chat","write":"Write to Omega","placeholder":"Ask Omega...","send":"Send","caption":"Public AI assistant. Do not share personal or financial information. History stays in this tab; web search queries are sent to the search provider.","interrupted":"The previous request was interrupted during navigation. It will not be resent automatically.","working":"Omega is responding…","busy":"The service is busy (HTTP {code}). Your message is saved; retry when the service is available.","invalid":"No valid response received (HTTP {code}).","timeout":"The request timed out; the server may still be processing it. The message was not resent.","network":"The API connection failed (network or CORS). Your message is saved.","failure":"The connection failed."},"ar":{"open":"فتح مساعد أوميغا","dialog":"المحادثة مع أوميغا","agent":"مساعد أوميغا","reset":"محادثة جديدة","close":"إغلاق المحادثة","write":"اكتب إلى أوميغا","placeholder":"اسأل أوميغا…","send":"إرسال","caption":"مساعد ذكاء اصطناعي عام. لا تشارك معلومات شخصية أو مالية. يبقى السجل في هذه التبويبة؛ ترسل عبارة البحث إلى مزود البحث.","interrupted":"انقطع الطلب السابق أثناء التنقل. لن يُعاد إرساله تلقائيًا.","working":"أوميغا يجيب الآن…","busy":"الخدمة مشغولة (HTTP {code}). رسالتك محفوظة؛ أعد المحاولة عند توفر الخدمة.","invalid":"لم يتم تلقي رد صالح (HTTP {code}).","timeout":"انتهت مهلة الانتظار؛ قد يستمر الخادم في معالجة الطلب. لم تُعد إرسال الرسالة.","network":"فشل الاتصال بواجهة API (الشبكة أو CORS). رسالتك محفوظة.","failure":"فشل الاتصال."}};
  if(locale) locale.register('chat',chatDictionary);
  const legacyEnglish = new Set(['open','dialog','agent','reset','close','write','placeholder','send','caption']);
  const tr = (key, vars={}) => locale ? locale.t('chat',key,vars) : chatDictionary[legacyEnglish.has(key)?'en':'fa'][key].replace(/\{(\w+)\}/g,(_,name)=>String(vars[name]??''));
  let statusKey='', statusVars={};
  const KEY = 'omega.chat.session.v1';
  const brandLogo = new URL('../operations/assets/core.svg', document.currentScript.src).href;
  const API = 'https://rpcnode.omegadn.ir/omega/chat';
  const modulePage = /\/(phi|pi|tau|psi|commander|theta|xi|delta|iota|operations)(\/|$)/.test(location.pathname);
  const fresh = () => ({open:modulePage, history:[], draft:'', pending:null});
  function cleanSources(value) {
    return Array.isArray(value)?value.slice(0,4).flatMap(x=>{
      if(!x||typeof x.url!=='string'||x.url.length>1800||typeof x.title!=='string')return [];
      try {const u=new URL(x.url);return u.protocol==='https:'&&!u.username&&!u.password&&(!u.port||u.port==='443')?[{title:x.title.slice(0,220),url:x.url}]:[];}catch(_){return [];}
    }):[];
  }
  function readState() {
  let state = fresh();
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) || 'null');
    if (saved && typeof saved === 'object') {
      state.open = typeof saved.open === 'boolean' ? saved.open : modulePage;
      state.history = Array.isArray(saved.history) ? saved.history.filter(x => x && ['user','assistant'].includes(x.role) && typeof x.content === 'string').slice(-12).map(x=>({role:x.role,content:x.content.slice(0,6000),sources:x.role==='assistant'?cleanSources(x.sources):[]})) : [];
      state.draft = typeof saved.draft === 'string' ? saved.draft.slice(0,1200) : '';
      state.pending = typeof saved.pending === 'string' ? saved.pending.slice(0,1200) : null;
    }
  } catch (_) {}
  return state;
  }
  let state = readState();
  let interrupted = Boolean(state.pending);
  if (state.pending) {state.draft ||= state.pending; state.pending = null;}
  let busy = false;
  function save() {try {sessionStorage.setItem(KEY,JSON.stringify(state));} catch (_) {}}
  const host = document.createElement('omega-agent-chat');
  host.style.cssText='position:fixed;right:0;bottom:0;z-index:2147483000;direction:ltr;isolation:isolate;';
  document.body.appendChild(host);
  const shadow = host.attachShadow({mode:'open'});
  shadow.innerHTML = '<style>'+
    ':host{font:14px Outfit,Vazirmatn,Arial,sans-serif;color:#142038}*{box-sizing:border-box}[hidden]{display:none!important}button,input{font:inherit}button{cursor:pointer}'+
    '.launch{position:fixed;bottom:20px;right:20px;width:52px;height:52px;border:0;border-radius:50%;background:transparent;color:#cc0000;padding:0;box-shadow:0 5px 20px #0003}'+
    '.panel{position:fixed;right:24px;bottom:24px;width:min(440px,calc(100vw - 32px));height:min(590px,calc(100dvh - 48px));background:#fff;border:1px solid #e1e4e9;border-radius:19px;box-shadow:0 18px 62px #1e2a4138;display:flex;flex-direction:column;overflow:hidden;color:#142038}'+
    '.launch img,.symbol img{display:block;width:100%;height:100%}.symbol{width:30px;height:30px;flex:none}.top{display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid #eceef2}.symbol{font-size:25px;color:#d71920}.top strong{font-size:16px}.top small{display:block;color:#727b88;font-size:11px}.close,.reset{border:0;background:#f2f3f6;border-radius:9px;color:#334;padding:6px 9px}.close{font-size:20px}.reset{margin-inline-start:auto;font-size:12px}'+
    '.log{flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:11px;overscroll-behavior:contain}.bubble{padding:11px 13px;border-radius:13px;line-height:1.75;white-space:pre-wrap;overflow-wrap:anywhere;max-width:93%;font-family:Vazirmatn,Outfit,Arial,sans-serif;font-size:13px}.user{background:#eaf0f9;align-self:flex-end}.assistant{background:#f4f5f7;align-self:flex-start}.assistant a{color:#275ba6;text-decoration:underline}.status{color:#475569;font-size:12px;margin:0;padding:0 15px;white-space:pre-wrap;overflow-wrap:anywhere}'+
    '.foot{display:flex;gap:6px;padding:12px;border-top:1px solid #eceef2}.foot input{flex:1;min-width:0;height:42px;padding:0 12px;border:1px solid #d7dce4;border-radius:11px;font:16px Vazirmatn,Outfit,Arial,sans-serif}.foot button{height:42px;padding:0 14px;background:#d71920;color:white;border:0;border-radius:11px}.foot button:disabled,.reset:disabled{opacity:.55;cursor:wait}.caption{padding:0 15px 9px;font-size:10px;color:#667085;text-align:center}'+
    '@media(max-width:720px){.panel{right:10px;bottom:10px;width:calc(100vw - 20px);height:min(610px,calc(100dvh - 20px))}.foot input{font-size:16px}.launch{right:12px;bottom:12px}}'+
    '@media(prefers-reduced-motion:no-preference){.panel:not([hidden]){animation:omega-chat-enter 260ms cubic-bezier(.22,.61,.36,1) both}@keyframes omega-chat-enter{from{opacity:0;transform:translateY(18px) scale(.985)}to{opacity:1;transform:translateY(0) scale(1)}}}'+
    '</style><button class="launch" type="button" aria-label="Open Omega Agent"><img src="'+brandLogo+'" alt=""></button><section class="panel" role="dialog" aria-modal="false" aria-label="Chat with Omega" hidden><div class="top"><span class="symbol"><img src="'+brandLogo+'" alt=""></span><div><strong>Omega Agent</strong><small>Hermes · Qwen3.5:4b</small></div><button class="reset" type="button">New chat</button><button class="close" type="button" aria-label="Close chat">×</button></div><div class="log" aria-live="polite"></div><p class="status" role="status" dir="auto"></p><form class="foot"><input aria-label="Write to Omega" maxlength="1200" placeholder="Ask Omega..." autocomplete="off" dir="auto"><button type="submit">Send</button></form><div class="caption">Public AI assistant. Do not share personal or financial information. History stays in this tab; web search queries are sent to the search provider.</div></section>';
  const panel=shadow.querySelector('.panel'), log=shadow.querySelector('.log'), field=shadow.querySelector('input'), send=shadow.querySelector('.foot button'), status=shadow.querySelector('.status'), launch=shadow.querySelector('.launch'), reset=shadow.querySelector('.reset');
  function setStatus(key='',vars={}){statusKey=key;statusVars=vars;status.textContent=key?tr(key,vars):'';}
  function localize(){
    if(locale){panel.dir=locale.get()==='en'?'ltr':'rtl';panel.lang=locale.get();}
    launch.setAttribute('aria-label',tr('open'));panel.setAttribute('aria-label',tr('dialog'));
    shadow.querySelector('.top strong').textContent=tr('agent');reset.textContent=tr('reset');
    shadow.querySelector('.close').setAttribute('aria-label',tr('close'));
    field.setAttribute('aria-label',tr('write'));field.placeholder=tr('placeholder');
    send.textContent=busy?'…':tr('send');shadow.querySelector('.caption').textContent=tr('caption');
    setStatus(statusKey,statusVars);
  }
  window.addEventListener('omega:locale',localize);
  localize();
  function bubble(message,role,sources=[]) {
    const el=document.createElement('div');el.className='bubble '+role;el.dir='auto';
    const valid=role==='assistant'?cleanSources(sources):[];
    if(!valid.length)el.textContent=message;
    else {
      const byUrl=new Map(valid.map(x=>[x.url,x.title]));
      message.split('\n').forEach((line,i)=>{
        if(i)el.append(document.createTextNode('\n'));
        if(byUrl.has(line.trim())){
          const link=document.createElement('a');link.href=line.trim();link.textContent=byUrl.get(line.trim())||line.trim();link.target='_blank';link.rel='noopener noreferrer';el.append(link);
        }else el.append(document.createTextNode(line));
      });
    }
    log.appendChild(el);log.scrollTop=log.scrollHeight;return el;
  }
  function render() {panel.hidden=!state.open;launch.hidden=state.open || !modulePage;log.scrollTop=log.scrollHeight;}
  function open(focus=true) {state.open=true;render();save();if(focus)field.focus({preventScroll:true});}
  function close() {state.open=false;render();save();}
  function clear() {if(busy)return;state=fresh();state.open=true;log.replaceChildren();field.value='';setStatus();open();save();}
  for (const turn of state.history) bubble(turn.content,turn.role,turn.sources);
  field.value=state.draft;
  if(interrupted)setStatus('interrupted');
  render();save();
  field.addEventListener('input',()=>{state.draft=field.value;save();});
  launch.onclick=()=>open(false);shadow.querySelector('.close').onclick=close;reset.onclick=clear;
  function updateBusy(value) {busy=value;send.disabled=reset.disabled=value;send.textContent=value?'…':tr('send');}
  async function submit(message) {
    const clean=String(message||'').trim().slice(0,1200);
    if(busy||!clean)return;
    open(false);state.pending=clean;state.draft='';field.value='';save();updateBusy(true);setStatus('working');
    const user=bubble(clean,'user');
    const ctl=new AbortController();const timer=setTimeout(()=>ctl.abort(),120000);
    try {
      const response=await fetch(API,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:clean,history:state.history.slice(-10).map(x=>({role:x.role,content:x.content.slice(0,800)}))}),cache:'no-store',signal:ctl.signal});
      const data=await response.json().catch(()=>null);
      if(response.status===429||response.status===503)throw Object.assign(Error('busy'),{localeKey:'busy',code:response.status});
      if(!response.ok||typeof data?.reply!=='string'||!data.reply.trim())throw Object.assign(Error('invalid'),{localeKey:'invalid',code:response.status});
      const sources=cleanSources(data.data?.sources);
      bubble(data.reply,'assistant',sources);
      state.history.push({role:'user',content:clean},{role:'assistant',content:data.reply.slice(0,6000),sources});state.history=state.history.slice(-12);
      setStatus();
    } catch(e) {
      user.remove();
      if(!field.value)field.value=clean;
      state.draft=field.value;
      setStatus(e.name==='AbortError'?'timeout':e instanceof TypeError?'network':e.localeKey||'failure',{code:e.code});
    } finally {
      clearTimeout(timer);state.pending=null;save();updateBusy(false);if(state.open && !matchMedia('(pointer:coarse)').matches)field.focus({preventScroll:true});
    }
  }
  shadow.querySelector('form').addEventListener('submit',e=>{e.preventDefault();submit(field.value);});
  window.addEventListener('beforeunload',e=>{if(busy){e.preventDefault();e.returnValue='';}});
  // Back/forward cache may restore an older page instance. Rehydrate the shared tab state.
  window.addEventListener('pageshow',e=>{if(!e.persisted||busy)return;state=readState();const wasPending=Boolean(state.pending);if(wasPending){state.draft ||= state.pending;state.pending=null;}log.replaceChildren();for(const turn of state.history)bubble(turn.content,turn.role,turn.sources);field.value=state.draft;setStatus(wasPending?'interrupted':'');render();save();});
  window.OmegaChat=Object.freeze({open,close,clear,submit});
  document.querySelector('.core')?.addEventListener('click',()=>open(false));
  const mainPrompt=document.querySelector('.prompt');
  if(mainPrompt) mainPrompt.addEventListener('submit',e=>{e.preventDefault();const el=mainPrompt.querySelector('input');if(el?.value.trim()&&!busy){const message=el.value;el.value='';submit(message);}});
})();
