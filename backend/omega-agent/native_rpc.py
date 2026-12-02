"""Restricted read-only adapter for non-EVM networks. No user-controlled upstream."""
import base64, binascii, datetime, json, re, threading, urllib.parse, urllib.request
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REGISTRY={a['network']:a for a in json.loads(Path(__file__).with_name('token_registry.json').read_text())['assets']}
SOL='https://api.mainnet-beta.solana.com'
SOL2='https://solana-rpc.publicnode.com'
TON='https://toncenter.com/api/v3'
TONAPI='https://tonapi.io/v2'
APT='https://aptos-rest.publicnode.com/v1'
GENESIS='5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d'
ALPHABET='123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
def request(url,body=None):
    req=urllib.request.Request(url,json.dumps(body).encode() if body is not None else None,{'Content-Type':'application/json','User-Agent':'Omega-RPC/1.0'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=5) as f:
        blob=f.read(4*1024*1024+1)
    if len(blob)>4*1024*1024: raise ValueError('size')
    return json.loads(blob)
def sol_rpc(method,params,endpoint=SOL):
    j=request(endpoint,{'jsonrpc':'2.0','id':1,'method':method,'params':params})
    if j.get('jsonrpc')!='2.0' or j.get('id')!=1 or 'error' in j or 'result' not in j: raise ValueError('rpc')
    return j['result']
def ton_get(path,params=None):
    return request(TON+path+('?' + urllib.parse.urlencode(params) if params else ''))
def uint(v):
    if isinstance(v,bool) or not re.fullmatch(r'[0-9]{1,78}',str(v)): raise ValueError('uint')
    return int(v)
def sol_address(s):
    if not isinstance(s,str) or not re.fullmatch(r'[1-9A-HJ-NP-Za-km-z]{32,44}',s): raise ValueError('address')
    n=0
    for ch in s:n=n*58+ALPHABET.index(ch)
    b=b'\0'*(len(s)-len(s.lstrip('1')))+n.to_bytes((n.bit_length()+7)//8,'big')
    if len(b)!=32: raise ValueError('address')
    return s
def ton_address(s):
    if not isinstance(s,str): raise ValueError('address')
    if re.fullmatch(r'(?:0|-1):[0-9a-fA-F]{64}',s): return s.upper()
    if not re.fullmatch(r'[A-Za-z0-9_-]{48}',s): raise ValueError('address')
    b=base64.urlsafe_b64decode(s)
    if len(b)!=36 or b[0] not in (0x11,0x51) or b[1] not in (0,255) or binascii.crc_hqx(b[:34],0).to_bytes(2,'big')!=b[34:]: raise ValueError('address')
    return str(int.from_bytes(b[1:2],'big',signed=True))+':'+b[2:34].hex().upper()
def apt_address(s):
    if not isinstance(s,str) or not re.fullmatch(r'0x[0-9a-fA-F]{1,64}',s): raise ValueError('address')
    return '0x'+s[2:].lower().zfill(64)
def units(v,d):
    a,b=divmod(v,10**d)
    return str(a)+('.'+str(b).zfill(d).rstrip('0') if b else '')
def native_status(chain):
    if chain=='solana':
        # Use the same upstream for identity and finalized slot.
        for endpoint in (SOL,SOL2):
            try:
                if sol_rpc('getGenesisHash',[],endpoint)!=GENESIS: raise ValueError('identity')
                return {'network':chain,'genesis_hash':GENESIS,'height':uint(sol_rpc('getSlot',[{'commitment':'finalized'}],endpoint)),'height_type':'finalized slot'}
            except (OSError,ValueError,TypeError,KeyError): pass
        raise ValueError('rpc')
    if chain=='ton':
        j=request(TONAPI+'/blockchain/masterchain-head')
        if j.get('global_id')!=-239 or j.get('workchain_id')!=-1: raise ValueError('identity')
        return {'network':chain,'height':uint(j['seqno']),'height_type':'indexed masterchain seqno','global_id':-239}
    if chain=='aptos':
        j=request(APT)
        if j.get('chain_id')!=1: raise ValueError('identity')
        return {'network':chain,'height':uint(j['block_height']),'height_type':'block height','chain_id':1,'ledger_version':str(uint(j['ledger_version']))}
    raise ValueError('network')
def native_balance(chain,address,token):
    r=REGISTRY[chain]; contract=r['contract']; scope='wallet'; slot=None
    if chain=='solana':
        addr=sol_address(address)
        if sol_rpc('getGenesisHash',[])!=GENESIS: raise ValueError('identity')
        if token:
            j=sol_rpc('getTokenAccountsByOwner',[addr,{'mint':contract},{'encoding':'jsonParsed','commitment':'finalized'}])
            slot=uint(j['context']['slot']); rows=j['value']
            if not isinstance(rows,list): raise ValueError('accounts')
            seen=set(); v=0
            for row in rows:
                key=sol_address(row['pubkey'])
                if key in seen: raise ValueError('duplicate')
                seen.add(key)
                if row['account']['owner']!='TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA': raise ValueError('program')
                info=row['account']['data']['parsed']['info']; a=info['tokenAmount']
                if info['owner']!=addr or info['mint']!=contract or a['decimals']!=r['decimals']: raise ValueError('mint')
                v+=uint(a['amount'])
            d=r['decimals']; symbol=r['variant']; scope='all returned finalized SPL token accounts'
        else:
            j=sol_rpc('getBalance',[addr,{'commitment':'finalized'}]);v=uint(j['value']);d=9;symbol='SOL';slot=uint(j['context']['slot'])
    elif chain=='ton':
        addr=ton_address(address);native_status(chain)
        if token:
            master=ton_address(contract)
            # TonAPI owner-specific indexed endpoint. Verify the canonical master and decimals.
            j=request(TONAPI+'/accounts/'+urllib.parse.quote(addr,safe=':')+'/jettons/'+urllib.parse.quote(master,safe=':'))
            if ton_address(j['jetton']['address'])!=master or j['jetton']['decimals']!=r['decimals']: raise ValueError('jetton')
            ton_address(j['wallet_address']['address']);v=uint(j['balance'])
            d=r['decimals'];symbol=r['variant'];scope='indexed canonical jetton wallet; index may lag'
        else:
            j=request(TONAPI+'/accounts/'+urllib.parse.quote(addr,safe=':'))
            if ton_address(j['address'])!=addr: raise ValueError('account')
            v=uint(j['balance']);d=9;symbol='TON';scope='indexed account state'
    elif chain=='aptos':
        addr=apt_address(address);native_status(chain)
        body={'function':'0x1::primary_fungible_store::balance','type_arguments':['0x1::object::ObjectCore'],'arguments':[addr,contract]} if token else {'function':'0x1::coin::balance','type_arguments':['0x1::aptos_coin::AptosCoin'],'arguments':[addr]}
        j=request(APT+'/view',body)
        if not isinstance(j,list) or len(j)!=1: raise ValueError('view')
        v=uint(j[0]);d=r['decimals'] if token else 8;symbol=r['variant'] if token else 'APT';scope='primary fungible store only' if token else 'native coin balance'
    else: raise ValueError('network')
    return {'network':chain,'address':address,'asset':symbol,'contract':contract if token else None,'raw':str(v),'decimals':d,'amount':units(v,d),'scope':scope,'slot':slot,'source':'omega-native-rpc','retrieved_at':datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}
ADMISSION=threading.BoundedSemaphore(6)
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,status,data):
        b=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.end_headers()
        try:self.wfile.write(b)
        except (BrokenPipeError,ConnectionResetError):pass
    def do_GET(self):
        if self.path=='/healthz':self.reply(200,{'service':'omega-native-rpc','status':'ready'})
        else:self.reply(404,{'error':'not_found'})
    def do_POST(self):
        ident=None
        def error(code,msg):self.reply(200,{'jsonrpc':'2.0','id':ident,'error':{'code':code,'message':msg}})
        m=re.fullmatch(r'/main/native/(solana|ton|aptos)',self.path)
        if not m:return self.reply(404,{'error':'not_found'})
        try:
            self.connection.settimeout(8)
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=2048:return self.reply(413,{'error':'size'})
            j=json.loads(self.rfile.read(size))
            if not isinstance(j,dict):return error(-32600,'Invalid request')
            ident=j.get('id')
            if not isinstance(ident,(int,str)) or isinstance(ident,bool) or len(str(ident))>64 or j.get('jsonrpc')!='2.0':return error(-32600,'Invalid request')
            method=j.get('method');p=j.get('params',[])
            if method not in ('getNetworkStatus','getBalance','getTokenBalance'):return error(-32601,'Read-only method not supported')
            if not isinstance(p,list) or len(p)!=(0 if method=='getNetworkStatus' else 1):return error(-32602,'Invalid params')
            if method!='getNetworkStatus':
                {'solana':sol_address,'ton':ton_address,'aptos':apt_address}[m[1]](p[0])
        except (ValueError,TypeError,KeyError,OSError):return error(-32602,'Invalid request or address')
        if not ADMISSION.acquire(False):return error(-32005,'Gateway busy')
        try:
            result=native_status(m[1]) if method=='getNetworkStatus' else native_balance(m[1],p[0],method=='getTokenBalance')
            self.reply(200,{'jsonrpc':'2.0','id':ident,'result':result})
        except (ValueError,TypeError,KeyError,AttributeError,OSError,OverflowError):error(-32000,'Valid upstream response unavailable')
        finally:ADMISSION.release()
if __name__=='__main__':ThreadingHTTPServer(('127.0.0.1',8779),Handler).serve_forever()
