"""Read-only public blockchain tools. No user-supplied URLs, methods or code."""
import datetime, hashlib, json, re, urllib.request, unicodedata, concurrent.futures
from pathlib import Path

CHAINS = {
    'ethereum': (1, 'Ethereum', 'ETH', 18),
    'arbitrum': (42161, 'Arbitrum One', 'ETH', 18),
    'optimism': (10, 'Optimism', 'ETH', 18),
    'avalanche': (43114, 'Avalanche C-Chain', 'AVAX', 18),
    'tron': (728126428, 'TRON', 'TRX', 6),
    'polygon': (137, 'Polygon', 'POL', 18),
    'bsc': (56, 'BNB Smart Chain', 'BNB', 18),
    'tokenomist-test': (7686601, 'Tokenomist Testnet', 'native units', 18),
    'tokenomist': (7686600, 'Tokenomist Mainnet', 'native units', 18),
}
REGISTRY = {a['network']:a for a in json.loads(Path(__file__).with_name('token_registry.json').read_text())['assets']}
USDT = REGISTRY['tron']['contract']
NATIVE = {'solana':'Solana','ton':'TON','aptos':'Aptos'}
EVM_USDT = ('ethereum','bsc','polygon','arbitrum','optimism','avalanche')
BASE = 'http://127.0.0.1:4000/main/evm/'
METHODS = frozenset(('eth_chainId','eth_blockNumber','eth_getBalance','eth_call','eth_getTransactionByHash','eth_getTransactionReceipt','eth_getBlockByNumber','eth_getBlockByHash'))
ALPHABET = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
ADDRESS = re.compile(r'(?<![A-Za-z0-9])(?:T[1-9A-HJ-NP-Za-km-z]{33}|0x[0-9a-fA-F]{40}|41[0-9a-fA-F]{40})(?![A-Za-z0-9])')
HASH = re.compile(r'(?<![A-Za-z0-9])(?:0x)?[0-9a-fA-F]{64}(?![A-Za-z0-9])')
def normalize(s):
    return unicodedata.normalize('NFKC', s).lower().replace('ي','ی').replace('ك','ک').replace('\u200c',' ').replace('ـ','')
def language(s):
    if re.search(r'رصيد|الرصيد|كم |ما هو|المحفظة|المعاملة|حالة |أحدث|تجزئة',s): return 'ar'
    if re.search(r'[پچژگکی]',s) or re.search(r'موجودی|کیف پول|چقدر|تراکنش|بلوک|شبکه|آخرین|تتر|وضعیت|سلام|این|همین|است',s): return 'fa'
    if re.search(r'[\u0600-\u06ff]',s): return 'ar'
    return 'en'
def words(s, pattern): return bool(re.search(pattern,s,re.I))
def chain_of(s):
    n=normalize(s)
    found=[]
    for key,pattern in [
        ('tron',r'\b(?:tron|trc\s*[- ]?20|trx)\b|ترون|ترونیکس|ترون\b'),
        ('polygon',r'\b(?:polygon|matic|pol)\b|پالیگان|پلیگان|بولیغون'),
        ('bsc',r'\b(?:bsc|bnb|bep\s*[- ]?20|binance smart chain)\b|بایننس|بینانس'),
        ('tokenomist-test',r'(?:tokenomist|توکنومیست|توکینومیست).{0,20}(?:testnet|آزمایشی|اختبار)'),
        ('tokenomist',r'tokenomist|توکنومیست|توکینومیست'),
        ('ethereum',r'\bethereum\b|اتریوم|إیثریوم|اثیریوم|إيثريوم'),
        ('arbitrum',r'\b(?:arbitrum|arb)\b|آربیتروم|اربیتروم|آربیتریوم|أربیتروم'),
        ('optimism',r'\b(?:optimism|op mainnet)\b|اپتیمیسم|آپتیمیسم|اپتیمیزم|أوبتیمیسم'),
        ('avalanche',r'\b(?:avalanche|avax|c-chain)\b|آوالانچ|اوالانچ|أفالانش'),
        ('ton',r'\b(?:ton|jetton|toncoin)\b|(?<![\w])تون(?: کوین)?(?![\w])'),
        ('aptos',r'\b(?:aptos|apt)\b|آپتوس|اپتوس|أبتوس'),
        ('bitcoin',r'\b(?:bitcoin|btc)\b|بیت کوین|بیتکوین|بیتکویین'),
        ('solana',r'\b(?:solana|spl)\b|سولانا')]:
        if words(n,pattern): found.append(key)
    if not found and words(n,r'\b(?:erc\s*[- ]?20|eth)\b'): found.append('ethereum')
    if 'tokenomist-test' in found and 'tokenomist' in found: found.remove('tokenomist')
    return found
def extract_addresses(text,chains):
    if len(chains)==1 and chains[0] in NATIVE:
        patterns={'solana':r'(?<![A-Za-z0-9])[1-9A-HJ-NP-Za-km-z]{32,44}(?![A-Za-z0-9])',
                  'ton':r'(?<![A-Za-z0-9_-])(?:(?:0|-1):[0-9a-fA-F]{64}|[A-Za-z0-9_-]{48})(?![A-Za-z0-9_-])',
                  'aptos':r'(?<![A-Za-z0-9])0x[0-9a-fA-F]{1,64}(?![A-Za-z0-9])'}
        return list(dict.fromkeys(re.findall(patterns[chains[0]],text)))
    return list(dict.fromkeys(ADDRESS.findall(text)))
def native_rpc(chain,method,params):
    if chain not in NATIVE or method not in ('getNetworkStatus','getBalance','getTokenBalance'): raise ValueError('unsupported')
    req=urllib.request.Request('http://127.0.0.1:8779/main/native/'+chain,json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}).encode(),{'Content-Type':'application/json'})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=22) as f: j=json.loads(f.read(65536))
    if j.get('jsonrpc')!='2.0' or j.get('id')!=1 or 'error' in j or j.get('result',{}).get('network')!=chain:raise ValueError('rpc')
    return j['result']
def token_balance(chain,addr):
    r=REGISTRY[chain]
    raw=rpc(chain,'eth_call',[{'to':r['contract'],'data':'0x70a08231'+addr[2:].zfill(64)},'latest'])
    if not isinstance(raw,str) or not re.fullmatch(r'0x[0-9a-fA-F]{64}',raw):raise ValueError('rpc')
    return quantity(raw),r['decimals'],r['variant']
def decode_address(a,chain):
    if a.startswith('T'):
        if chain!='tron': raise ValueError('address')
        v=0
        for c in a: v=v*58+ALPHABET.index(c)
        b=v.to_bytes((v.bit_length()+7)//8,'big')
        if len(b)!=25 or b[0]!=65 or hashlib.sha256(hashlib.sha256(b[:21]).digest()).digest()[:4]!=b[21:]: raise ValueError('address')
        return '0x'+b[1:21].hex()
    if a.startswith('41') and len(a)==42:
        if chain!='tron': raise ValueError('address')
        return '0x'+a[2:].lower()
    if re.fullmatch(r'0x[0-9a-fA-F]{40}',a): return a.lower()
    raise ValueError('address')
def rpc(chain,method,params):
    if chain not in CHAINS or method not in METHODS: raise ValueError('unsupported')
    req=urllib.request.Request(BASE+str(CHAINS[chain][0]),json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}).encode(),{'Content-Type':'application/json'})
    # Reject redirects; endpoint is fixed and local.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=6) as f:
        data=f.read(4*1024*1024+1)
    if len(data)>4*1024*1024: raise ValueError('rpc')
    j=json.loads(data)
    if not isinstance(j,dict) or j.get('jsonrpc')!='2.0' or j.get('id')!=1 or 'error' in j or 'result' not in j: raise ValueError('rpc')
    return j['result']
def quantity(s):
    if not isinstance(s,str) or not re.fullmatch(r'0x[0-9a-fA-F]{1,64}',s): raise ValueError('rpc')
    return int(s,16)
def amount(v,dec):
    a,b=divmod(v,10**dec)
    return format(a,',')+('.'+str(b).zfill(dec).rstrip('0') if b else '')
def message(lang,fa,en,ar): return {'fa':fa,'en':en,'ar':ar}[lang]
def contextual_query(text, history):
    """Reuse only recent user-supplied wallet context; never assistant claims."""
    n=normalize(text)
    chains=chain_of(text)
    addresses=extract_addresses(text,chains)
    bal=r'\bbalance\b|\bholdings\b|موجودی|مانده|رصید|تعداد.{0,12}تتر|چند.{0,16}تتر|تتر.{0,16}(?:داره|دارد|چند|چقدر)'
    tether=r'\b(?:usdt0?|tether)\b|تتر|تیثر'
    follow=r'اینم|این هم|این یکی|اونم|آن هم|همین|همان|همون|\b(?:same|this one|that one|too|also|as well)\b|هذا|نفس|أيضا|از سرویس.{0,15}rpc.{0,20}استفاده|use.{0,20}rpc'
    other=r'\b(?:history|transaction|block|withdraw|transfer|send|sign|approve|buy|sell|usdc|dai|btc)\b|تاریخچه|تراکنش|بلوک|ردیابی|انتقال|ارسال کن|برداشت|امضا'
    native=r'\b(?:trx|eth|bnb|pol|avax|sol|apt|toncoin)\b|ارز اصلی|کوین اصلی'
    if words(n,other): return text
    users=[x.get('content','') for x in history if x.get('role')=='user']
    if not users:return text
    recent=users[-1]
    prior=next((x for x in reversed(users) if words(normalize(x),bal)),None)
    current_balance=words(n,bal)
    address_only=bool(addresses) and not re.sub(r'[\s،,.!?؟:;]+','',ADDRESS.sub('',text))
    is_follow=bool(prior and (address_only or words(n,follow) or (current_balance and not addresses)))
    # A user can clarify the network/asset in the next message after an address.
    if current_balance and not addresses:
        a=extract_addresses(recent,chains or chain_of(recent))
        if len(a)==1: addresses=a; text+=' '+a[0]
    if is_follow and not addresses and words(n,follow):
        a=extract_addresses(recent,chains or chain_of(recent)) or extract_addresses(prior,chains or chain_of(prior))
        if len(a)==1:addresses=a;text+=' '+a[0]
    if is_follow and addresses:
        if not current_balance:
            text+=' balance' if language(prior)=='en' else ' موجودی'
        if not words(n,tether) and not words(n,native) and words(normalize(prior),tether):
            text+=' USDT'
        if not chains:
            if all(a.startswith('T') or a.startswith('41') for a in addresses):
                text+=' TRON'
            else:
                pc=chain_of(prior)
                if len(pc)==1 and pc[0]!='tron':text+=' '+pc[0]
    return text

def answer(text,history=()):
    """Return None for ordinary chat, or a grounded localized tool response."""
    original_language=language(text)
    text=contextual_query(text,history)
    n=normalize(text); l=language(text) if original_language=='en' else original_language
    def t(f,e,a): return message(l,f,e,a)
    def response(reply,tool=None,**meta):
        return {'reply':reply,'agent':'omega','model':'qwen3.5:4b','tool':tool,'data':meta or None}
    def error(f,e,a): return response(t(f,e,a))
    balance=words(n,r'\b(balance|holdings|how much|funds)\b|موجودی|مانده|تعداد.{0,12}تتر|چند.{0,16}تتر|تتر.{0,16}(?:داره|دارد|چند|چقدر)|چقدر.*(?:تتر|ترون|ارز)|رصید|کم یملک|کم لدیه')
    history_request=words(n,r'\b(history|all transactions|transaction history|trace funds|wallet activity)\b|تاریخچه|تمام تراکنش|همه تراکنش|ردیابی|سابقه|سجل|تتبع|جمیع المعاملات')
    write_request=words(n,r'\b(send|transfer|withdraw|sign|approve|broadcast|private key|seed phrase|buy|sell)\b|ارسال کن|انتقال بده|برداشت کن|امضا کن|کلید خصوصی|عبارت بازیابی|أرسل|ارسل|حول|اسحب|وقع|مفتاح خاص')
    network=words(n,r'\b(network status|rpc status|chain id|latest block|block height|network health)\b|وضعیت.*شبکه|وضعیت.*rpc|آخرین بلوک|ارتفاع بلوک|شماره آخرین بلوک|حالة الشبکة|احدث کتلة|أحدث کتلة|آخر کتلة')
    tx=words(n,r'\b(transaction|txid|tx hash|tx status|receipt|confirmations)\b|تراکنش|هش تراکنش|معاملة|المعاملة|تجزئة المعاملة|تاکید')
    block=words(n,r'\b(block|block hash)\b|بلوک|کتلة|الکتلة')
    usdt=words(n,r'\busdt0?\b|\btether\b|تتر|تیثر')
    chains=chain_of(text)
    addresses=extract_addresses(text,chains)
    hashes=list(dict.fromkeys(HASH.findall(text)))
    multi=balance and usdt and words(n,r'\ball\s+(?:supported\s+)?evm\b|(?:همه|تمام|کل)\s+شبکه.{0,12}evm|جمیع شبکات.{0,10}evm')
    # No state is trusted from prior assistant replies. Explicit references may
    # reuse a single address/network from the latest relevant user message.
    if not addresses and balance and words(n,r'\b(same|that|this wallet|its balance)\b|همین|همان|این کیف|اون کیف|هذا|نفس|تلک'):
        for item in reversed(history):
            if item.get('role')!='user': continue
            prior=item.get('content','')
            pa=extract_addresses(prior,chains or chain_of(prior))
            if pa:
                addresses=pa
                if not chains: chains=chain_of(prior)
                break
    if not (balance or network or tx or block or history_request or (write_request and (addresses or chains))):
        if addresses:
            return error('آدرس دریافت شد. موجودی تتر یا ارز اصلی شبکه را می‌خواهید؟','Address received. Do you want the USDT or native balance?','تم استلام العنوان. هل تريد رصيد USDT أم العملة الأصلية؟')
        return None
    # Do not intercept generic educational questions with no concrete target.
    if not (addresses or hashes or chains or re.search(r'\d',n)) and words(n,r'what is|how does|what are|چیست|چیه|چگونه|ما هو|کیف یعمل') and not balance: return None
    if write_request and not (balance or history_request):
        return error('ایجنت فقط اطلاعات عمومی بلاکچین را می‌خواند و تراکنش ارسال یا امضا نمی‌کند.','The agent is read-only and cannot send or sign transactions.','المساعد للقراءة فقط ولا يرسل المعاملات أو يوقعها.')
    if history_request:
        return error('تاریخچه کامل و ردیابی وجوه هنوز آماده نیست؛ Indexer تتر در مرحله آزمایشی است. موجودی یا یک تراکنش مشخص را می‌توانم از RPC بررسی کنم.','Complete wallet history and fund tracing are not available yet. The USDT indexer is a pilot; live balances and individual transactions are supported.','سجل المحفظة الكامل وتتبع الأموال غير متاحين بعد؛ مفهرس USDT تجريبي. يمكن الاستعلام عن الرصيد والمعاملات الفردية.')
    if not chains and addresses and all(a.startswith('T') or a.startswith('41') for a in addresses): chains=['tron']
    if balance and len(addresses)!=1:
        return error('لطفاً یک آدرس معتبر کیف پول وارد کنید.','Please provide exactly one valid wallet address.','يرجى إدخال عنوان محفظة واحد صالح.')
    if multi:
        if len(addresses)!=1 or not re.fullmatch(r'0x[0-9a-fA-F]{40}',addresses[0]):
            return error('برای استعلام چندشبکه‌ای یک آدرس EVM وارد کنید.','Provide one EVM address for a multi-network lookup.','أدخل عنوان EVM واحدا للاستعلام متعدد الشبكات.')
        if words(n,r'\b(yesterday|historical|at block|last week|ago)\b|دیروز|هفته قبل|در تاریخ|در بلوک|گذشته|أمس|امس|سابقا|تاریخی'):
            return error('موجودی تاریخی پشتیبانی نمی‌شود.','Historical balances are not supported.','الأرصدة التاريخية غير مدعومة.')
        addr=addresses[0].lower()
        def fetch_one(c):
            try:
                if quantity(rpc(c,'eth_chainId',[]))!=CHAINS[c][0]:raise ValueError('chain')
                v,d,label=token_balance(c,addr)
                return {'network':c,'variant':label,'raw':str(v),'decimals':d,'amount':amount(v,d)}
            except (ValueError,TypeError,KeyError,OSError,AttributeError):return {'network':c,'error':'unavailable'}
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool: rows=list(pool.map(fetch_one,EVM_USDT))
        lines=[t('موجودی اسمی تتر و نسخه‌های آن در شبکه‌های EVM پشتیبانی‌شده:','Nominal Tether and variant balances on supported EVM networks:','أرصدة تيثر الاسمية ونسخها على شبكات EVM المدعومة:')]
        for r in rows:
            lines.append(CHAINS[r['network']][1]+': '+(r['amount']+' '+r['variant'] if 'amount' in r else t('در دسترس نیست','Unavailable','غير متاح')))
        complete=all('raw' in r for r in rows)
        total=amount(sum(int(r['raw'])*10**(18-r['decimals']) for r in rows),18) if complete else None
        lines.append(t('مجموع اسمی (نه ارزش بازار): ','Nominal total (not market value): ','المجموع الاسمي (ليس القيمة السوقية): ')+total if complete else t('به دلیل خطای یک یا چند شبکه مجموع کامل ارائه نمی‌شود.','Complete total withheld because a network failed.','لا يتوفر المجموع الكامل بسبب فشل شبكة.'))
        lines.append(t('منبع: eRPC امگا. ترون و شبکه‌های غیر EVM در این جمع نیستند.','Source: Omega eRPC. TRON and non-EVM networks are excluded.','المصدر: eRPC أوميغا. لا يشمل ترون والشبكات غير EVM.'))
        return response('\n'.join(lines),'get_multi_token_balance',address=addr,balances=rows,complete=complete,nominal_total=total)
    if len(chains)!=1:
        return error('لطفاً یک شبکه مشخص کنید: TRON، Ethereum، BSC، Polygon، Arbitrum، Optimism، Avalanche، Solana، TON، Aptos یا Tokenomist.','Specify exactly one supported network.','حدد شبكة مدعومة واحدة.')
    chain=chains[0]
    if chain not in CHAINS and chain not in NATIVE:
        return error('این شبکه فعلاً در RPC داخلی پشتیبانی نمی‌شود.','This network is not currently supported by the internal RPC.','هذه الشبكة غير مدعومة حاليًا في RPC الداخلي.')
    if balance and words(n,r'\b(yesterday|historical|at block|last week|ago)\b|دیروز|هفته قبل|در تاریخ|در بلوک|گذشته|أمس|امس|سابقا|تاریخی'):
        return error('ابزار موجودی فعلاً فقط آخرین وضعیت قابل دریافت را بررسی می‌کند؛ موجودی تاریخی پشتیبانی نمی‌شود.','Only the latest available balance is supported, not historical balances.','تدعم الأداة أحدث رصيد متاح فقط، وليس الأرصدة التاريخية.')
    if balance and usdt and chain not in REGISTRY:
        return error('تتر معتبر برای این شبکه تعریف نشده است.','No registered Tether asset on this network.','لا يوجد أصل تيثر مسجل لهذه الشبكة.')
    if balance and words(n,r'\b(usdc|dai|wbtc|shib|link|doge|xrp|token|erc20 token)\b|توکن|رمز مميز') and not usdt:
        return error('موجودی توکن فقط برای تتر ثبت‌شده پشتیبانی می‌شود.','Token balances support registered Tether assets only.','أرصدة الرموز تدعم أصول تيثر المسجلة فقط.')
    if chain in NATIVE:
        try:
            if balance:
                r=native_rpc(chain,'getTokenBalance' if usdt else 'getBalance',[addresses[0]])
                if r.get('address')!=addresses[0] or not re.fullmatch(r'[0-9]{1,78}',r['raw']):raise ValueError('rpc')
                if usdt and (r.get('contract')!=REGISTRY[chain]['contract'] or r.get('decimals')!=REGISTRY[chain]['decimals'] or r.get('asset')!=REGISTRY[chain]['variant']):raise ValueError('asset')
                v=amount(int(r['raw']),r['decimals'])
                scope=t('محدوده: حساب‌های توکن نهایی‌شده','Scope: finalized token accounts','النطاق: حسابات الرموز النهائية') if chain=='solana' and usdt else t('محدوده: داده ایندکس‌شده؛ احتمال تأخیر وجود دارد.','Scope: indexed data may lag.','النطاق: بيانات مفهرسة قد تتأخر.') if chain=='ton' else t('محدوده: فقط Primary Fungible Store','Scope: primary fungible store only','النطاق: المخزن الأساسي للأصل فقط') if chain=='aptos' and usdt else ''
                reply=t(f'موجودی در شبکه {NATIVE[chain]}:\n{v} {r["asset"]}\nآدرس: {addresses[0]}',f'Balance on {NATIVE[chain]}:\n{v} {r["asset"]}\nAddress: {addresses[0]}',f'الرصيد على {NATIVE[chain]}:\n{v} {r["asset"]}\nالعنوان: {addresses[0]}')
                return response(reply+'\n'+scope+'\n'+t('منبع: درگاه Native RPC امگا','Source: Omega native RPC gateway','المصدر: بوابة RPC الأصلية لأوميغا'), 'get_token_balance' if usdt else 'get_balance',**{**r,'amount':v})
            if network and not tx:
                r=native_rpc(chain,'getNetworkStatus',[])
                return response(t(f'شبکه {NATIVE[chain]} پاسخ می‌دهد. ارتفاع/اسلات: {r["height"]:,}',f'{NATIVE[chain]} is responding. Height/slot: {r["height"]:,}',f'شبكة {NATIVE[chain]} تستجيب. الارتفاع: {r["height"]:,}'),'get_network_status',**r)
            return error('در این شبکه فعلاً موجودی و وضعیت شبکه پشتیبانی می‌شود، نه جستجوی تراکنش و بلوک.','This network currently supports balances and network status, not individual transaction or block lookup.','تدعم هذه الشبكة الأرصدة وحالة الشبكة حاليا، لا البحث الفردي عن المعاملات والكتل.')
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError,OSError):
            return error('پاسخ معتبر از RPC دریافت نشد؛ این خطا به معنی موجودی صفر نیست.','A valid RPC response could not be obtained. This does not mean the balance is zero.','تعذر الحصول على استجابة صالحة؛ لا يعني ذلك أن الرصيد صفر.')
    if tx and not balance and not network and not block and len(hashes)!=1:
        return error('لطفاً یک هش تراکنش ۳۲ بایتی وارد کنید.','Please provide one 32-byte transaction hash.','يرجى إدخال تجزئة معاملة واحدة بطول 32 بايت.')
    source=t('منبع: eRPC سرور امگا؛ درخواست با آخرین وضعیت قابل دریافت انجام شد.','Source: Omega server eRPC; latest data available via RPC.','المصدر: eRPC على خادم أوميغا؛ أحدث بيانات متاحة عبر RPC.')
    name=CHAINS[chain][1]; cid=CHAINS[chain][0]
    stamp=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    try:
        if balance:
            try: addr=decode_address(addresses[0],chain)
            except ValueError: return error('آدرس با شبکه انتخابی سازگار نیست یا چک‌سام نامعتبر است.','The address does not match the selected network or has an invalid checksum.','العنوان لا يطابق الشبكة المختارة أو مجموع التحقق غير صالح.')
        if quantity(rpc(chain,'eth_chainId',[]))!=cid: raise ValueError('chain')
        if balance:
            if usdt:
                v,dec,symbol=token_balance(chain,addr);tool='get_token_balance'
            else:
                v=quantity(rpc(chain,'eth_getBalance',[addr,'latest']))
                symbol,dec=CHAINS[chain][2:]
                # Tokenomist decimals/symbol are not independently verified:
                # show exact raw units, not an assumed display conversion.
                if chain.startswith('tokenomist'): dec=0
                tool='get_balance'
            value=amount(v,dec)
            reply=t(f'موجودی کیف پول در شبکه {name}:\n{value} {symbol}\nآدرس: {addresses[0]}\n{source}',f'Wallet balance on {name}:\n{value} {symbol}\nAddress: {addresses[0]}\n{source}',f'رصيد المحفظة على {name}:\n{value} {symbol}\nالعنوان: {addresses[0]}\n{source}')
            reply += '\n'+t('زمان درخواست (UTC): ','Requested at (UTC): ','وقت الطلب (UTC): ')+stamp
            return response(reply,tool,chain_id=cid,address=addresses[0],asset=symbol,contract=REGISTRY[chain]['contract'] if usdt else None,raw=str(v),decimals=dec,amount=value,source='omega-erpc',retrieved_at=stamp,block_tag='latest')
        if network and not (tx and hashes) and not (block and (hashes or re.search(r'(?:block(?:\s+(?:number|height))?|بلوک(?: شماره)?|کتلة(?: رقم)?)\s*[:#]?\s*[0-9۰-۹٠-٩]+',n))):
            h=quantity(rpc(chain,'eth_blockNumber',[]))
            return response(t(f'شبکه {name} پاسخ می‌دهد.\nآخرین ارتفاع بلوک: {h:,}\n{source}',f'{name} is responding.\nLatest block height: {h:,}\n{source}',f'شبكة {name} تستجيب.\nارتفاع أحدث كتلة: {h:,}\n{source}'),'get_network_status',chain_id=cid,block_number=h,retrieved_at=stamp)
        if block and not (tx and hashes and not words(n,r'block hash|هش بلوک|تجزئة الکتلة')):
            if len(hashes)==1:
                b=rpc(chain,'eth_getBlockByHash',['0x'+hashes[0].removeprefix('0x'),False])
            elif len(hashes)>1:
                return error('فقط یک هش بلوک وارد کنید.','Provide only one block hash.','أدخل تجزئة كتلة واحدة فقط.')
            else:
                m=re.search(r'(?:block(?:\s+(?:number|height))?|بلوک(?: شماره)?|کتلة(?: رقم)?)\s*[:#]?\s*([0-9۰-۹٠-٩]+)',n)
                if not m: return error('شماره یا هش بلوک را وارد کنید.','Enter a block number or hash.','أدخل رقم الكتلة أو تجزئتها.')
                height=int(m[1])
                if height>=2**64: raise ValueError('height')
                b=rpc(chain,'eth_getBlockByNumber',[hex(height),False])
            if b is None: return error('بلوک یافت نشد.','Block not found.','لم يتم العثور على الكتلة.')
            h=quantity(b['number']); count=len(b['transactions']); ts=datetime.datetime.fromtimestamp(quantity(b['timestamp']),datetime.timezone.utc).isoformat() if not chain=='tron' else None
            # TRON EVM timestamp mapping varies; omit timestamp instead of guessing.
            bh=b['hash']
            if not isinstance(bh,str) or not re.fullmatch(r'0x[0-9a-fA-F]{64}',bh): raise ValueError('rpc')
            return response(t(f'بلوک {h:,} در {name}\nتعداد تراکنش‌ها: {count:,}\nهش: {bh}\n{source}',f'Block {h:,} on {name}\nTransactions: {count:,}\nHash: {bh}\n{source}',f'الكتلة {h:,} على {name}\nعدد المعاملات: {count:,}\nالتجزئة: {bh}\n{source}'),'get_block',chain_id=cid,block_number=h,transaction_count=count,block_hash=bh,timestamp=ts,retrieved_at=stamp)
        if tx:
            if len(hashes)!=1: return error('یک هش تراکنش وارد کنید.','Provide one transaction hash.','أدخل تجزئة معاملة واحدة.')
            h='0x'+hashes[0].removeprefix('0x').lower()
            txdata=rpc(chain,'eth_getTransactionByHash',[h])
            if txdata is None: return error('تراکنش در این شبکه یافت نشد.','Transaction not found on this network.','لم يتم العثور على المعاملة في هذه الشبكة.')
            if txdata.get('hash','').lower()!=h: raise ValueError('rpc')
            receipt=rpc(chain,'eth_getTransactionReceipt',[h])
            if receipt is not None and receipt.get('transactionHash','').lower()!=h: raise ValueError('rpc')
            st=receipt.get('status') if receipt else None
            status=t('موفق (طبق رسید، نه تضمین نهایی‌شدن)','Success (receipt, not finality guarantee)','ناجحة (وفق الإيصال، لا ضمان للنهائية)') if st=='0x1' else t('ناموفق','Failed','فاشلة') if st=='0x0' else t('تأیید نهایی نشده / نامشخص','Pending or unknown','قيد الانتظار أو غير معروفة')
            sender=txdata.get('from'); receiver=txdata.get('to')
            for addr in [sender,receiver]:
                if addr is not None and (not isinstance(addr,str) or not re.fullmatch(r'0x[0-9a-fA-F]{40}',addr)): raise ValueError('rpc')
            height=quantity(txdata['blockNumber']) if txdata.get('blockNumber') is not None else None
            status_only=words(n,r'\b(status|confirmed|confirmations|receipt)\b|وضعیت|تایید|تأیید|حالة')
            return response(t(f'تراکنش در {name}\nوضعیت رسید: {status}\nبلوک: {height if height is not None else "—"}\nمبدأ (hex): {sender or "—"}\nمقصد (hex): {receiver or "—"}\nهش: {h}\n{source}',f'Transaction on {name}\nReceipt status: {status}\nBlock: {height if height is not None else "—"}\nFrom (hex): {sender or "—"}\nTo (hex): {receiver or "—"}\nHash: {h}\n{source}',f'معاملة على {name}\nحالة الإيصال: {status}\nالكتلة: {height if height is not None else "—"}\nمن (hex): {sender or "—"}\nإلى (hex): {receiver or "—"}\nالتجزئة: {h}\n{source}'),'get_transaction_status' if status_only else 'get_transaction',chain_id=cid,tx_hash=h,receipt_status=st,block_number=height,from_address=sender,to_address=receiver,retrieved_at=stamp)
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError,OSError) as exc:
        # Never pass upstream error messages or internal configuration to visitors.
        return error('دریافت اطلاعات معتبر از RPC موفق نبود. لطفاً بعداً دوباره امتحان کنید. این خطا به معنی موجودی صفر نیست.','A valid RPC response could not be obtained. Please retry later. This does not mean the balance is zero.','تعذر الحصول على استجابة RPC صالحة. حاول لاحقًا. لا يعني ذلك أن الرصيد صفر.')
    return None
