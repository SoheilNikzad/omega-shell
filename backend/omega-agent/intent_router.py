"""Constrained local model routing; RPC execution stays in the allowlisted tools."""
import json
import re
import urllib.request
import blockchain_tools as b

MODEL='qwen3.5:4b'
SCHEMA={'type':'object','properties':{'intent':{'type':'string','enum':['native_balance','usdt_balance','web_search','chat']}},'required':['intent'],'additionalProperties':False}
WEB=r'جست[‌ ]?وجو|سرچ|بگرد|اینترنت|وبگردی|وب گردی|اخبار|چه خبر|قیمت لحظه|قیمت امروز|نرخ امروز|قیمت.{0,30}الان|\b(?:search|browse|look up|latest news|news today|current price|web search)\b|ابحث|بحث عن|أخبار|الإنترنت'
WALLET=r'کیف پول|دارایی|موجودی|مانده|تتر|آدرس|\b(?:wallet|holdings|balance|address|usdt)\b|محفظة|رصيد'
SENSITIVE=r'private key|seed phrase|password|api key|رمز عبور|کلید خصوصی|عبارت بازیابی|کد ملی|توکن دسترسی|مفتاح خاص'
IDENTIFIER=re.compile(r'(?<![A-Za-z0-9])(?:[1-9A-HJ-NP-Za-km-z]{30,64}|[A-Fa-f0-9]{32,64}|[A-Za-z0-9_-]{48})(?![A-Za-z0-9])')
UNSAFE_INTENT=r'\b(?:withdraw|transfer|send|sign|approve|broadcast|buy|sell|usdc|dai|btc|historical|yesterday)\b|انتقال|ارسال کن|برداشت|امضا|دیروز|تاریخی|در تاریخ|کلید خصوصی|عبارت بازیابی'

def classify(text, history):
    users=[x.get('content','')[:500] for x in history if x.get('role')=='user'][-3:]
    payload={'model':MODEL,'stream':False,'think':False,'format':SCHEMA,'options':{'temperature':0,'num_predict':80,'num_ctx':2048},'messages':[
        {'role':'system','content':'Classify the last request, using the user conversation only for clear references. native_balance=live native wallet balance, usdt_balance=live Tether balance, web_search=explicit public web search or request for current factual information, chat=everything else. Wallet balance and transaction requests are never web_search. Do not produce parameters or execute anything.'},
        {'role':'user','content':json.dumps({'message':text,'previous_user_messages':users},ensure_ascii=False)}]}
    req=urllib.request.Request('http://127.0.0.1:11434/api/chat',json.dumps(payload).encode(),{'Content-Type':'application/json'})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=18) as res:
            data=json.loads(res.read(65536))
        intent=json.loads(data['message']['content'])['intent']
        return intent if intent in SCHEMA['properties']['intent']['enum'] else 'chat'
    except (OSError,ValueError,TypeError,KeyError):return 'chat'

def may_search(text):
    n=b.normalize(text)
    if b.ADDRESS.search(text) or b.HASH.search(text) or IDENTIFIER.search(text) or b.words(n,SENSITIVE):
        return False
    if re.search(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|(?:\+?\d[\s-]?){10,}',text):
        return False
    return True

def choose(text,history):
    """Return a grounded RPC reply or a bounded next operation."""
    result=b.answer(text,history)
    n=b.normalize(text)
    chains=b.chain_of(text)
    addresses=b.extract_addresses(text,chains)
    if result is not None:
        if result.get('tool') or not addresses or b.words(n,UNSAFE_INTENT):
            return result,'chat'
        # Only the address-without-operation clarification can use semantic
        # routing. All validation errors remain authoritative.
        if not result['reply'].startswith(('آدرس دریافت شد.','Address received.','تم استلام العنوان.')):
            return result,'chat'
        if len(addresses)!=1 or text.strip()==addresses[0]:return result,'chat'
        intent=classify(text,history)
        if intent in ('native_balance','usdt_balance'):
            user_context=' '.join([text]+[x.get('content','') for x in history[-6:] if x.get('role')=='user'])
            if intent=='usdt_balance' and not b.words(b.normalize(user_context),r'\b(?:usdt0?|tether)\b|تتر|تیثر'):
                return result,'chat'
            q=text+(' USDT balance' if intent=='usdt_balance' else ' balance')
            return b.answer(q,history),'chat'
        return result,'chat'
    if may_search(text) and (b.words(n,WEB) or re.search(r"https://",text,re.I)):
        return None,'web_search'
    if not b.words(n,UNSAFE_INTENT) and b.words(n,WALLET):
        intent=classify(text,history)
        if intent in ('native_balance','usdt_balance'):
            user_context=' '.join([text]+[x.get('content','') for x in history[-6:] if x.get('role')=='user'])
            if intent=='usdt_balance' and not b.words(b.normalize(user_context),r'\b(?:usdt0?|tether)\b|تتر|تیثر'):
                return None,'chat'
            q=text+(' USDT balance' if intent=='usdt_balance' else ' balance')
            return b.answer(q,history),'chat'
        if intent=='web_search' and may_search(text):
            return None,'web_search'
    if may_search(text) and b.words(n,r'\b(?:current|today|latest|now)\b|امروز|الان|جدیدترین|آخرین|به روز|به‌روز|حالا|حال حاضر|اليوم|الآن'):
        if classify(text,history)=='web_search':return None,'web_search'
    return None,'chat'
