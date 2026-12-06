import unittest
from unittest.mock import patch
import blockchain_tools as b

A='TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t'
H='0x'+'ab'*32
E='0x'+'12'*20
class Tools(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        self.p=patch.object(b,'rpc',side_effect=self.rpc)
        self.p.start()
        self.addCleanup(self.p.stop)
    def rpc(self,c,m,p):
        self.calls.append((c,m,p))
        return {
            'eth_chainId':hex(b.CHAINS[c][0]),
            'eth_call':'0x'+format(1234567890123456789,'064x'),
            'eth_getBalance':'0x1e8480',
            'eth_blockNumber':'0x64',
            'eth_getTransactionByHash':{'hash':H,'from':E,'to':E,'blockNumber':'0x5a'},
            'eth_getTransactionReceipt':{'transactionHash':H,'status':'0x1'},
            'eth_getBlockByNumber':{'number':'0x5a','hash':H,'timestamp':'0x64','transactions':[H]},
            'eth_getBlockByHash':{'number':'0x5a','hash':H,'timestamp':'0x64','transactions':[H]},
        }[m]
    def test_three_languages(self):
        for q,word in [(f'موجودی تتر {A}','موجودی'),(f'USDT balance of {A}','Wallet balance'),(f'كم رصيد USDT في {A}','رصيد')]:
            r=b.answer(q)
            self.assertEqual(r['tool'],'get_token_balance')
            self.assertIn(word,r['reply'])
            self.assertEqual(r['data']['amount'],'1,234,567,890,123.456789')
            self.assertEqual(self.calls[-1][2][0]['data'],'0x70a08231'+b.USDT[2:].zfill(64))
    def test_evm_token_registry(self):
        for c in b.EVM_USDT:
            r=b.answer(f'USDT balance {E} on {c}')
            self.assertEqual(r['tool'],'get_token_balance',c)
            self.assertEqual(r['data']['decimals'],b.REGISTRY[c]['decimals'])
            self.assertEqual(self.calls[-1][2][0]['to'],b.REGISTRY[c]['contract'])
    def test_multi(self):
        r=b.answer(f'USDT balance {E} on all EVM networks')
        self.assertEqual(r['tool'],'get_multi_token_balance')
        self.assertEqual(len(r['data']['balances']),6)
        self.assertTrue(r['data']['complete'])
    def test_non_evm(self):
        for c,a in [('solana','11111111111111111111111111111111'),('ton',b.REGISTRY['ton']['contract']),('aptos','0x1')]:
            asset=b.REGISTRY[c]
            with patch.object(b,'native_rpc',return_value={'network':c,'address':a,'asset':asset['variant'],'contract':asset['contract'],'raw':'1234567','decimals':6}) as m:
                r=b.answer(f'USDT balance {a} on {c}')
                self.assertEqual(r['tool'],'get_token_balance',c)
                self.assertEqual(r['data']['amount'],'1.234567')
                m.assert_called_once_with(c,'getTokenBalance',[a])
    def test_multi_partial(self):
        orig=self.rpc
        def fail(c,m,p):
            if c=='bsc':raise OSError('unavailable')
            return orig(c,m,p)
        with patch.object(b,'rpc',side_effect=fail):
            r=b.answer(f'USDT balance {E} on all EVM networks')
            self.assertFalse(r['data']['complete'])
            self.assertIsNone(r['data']['nominal_total'])
    def test_native(self):
        r=b.answer(f'موجودی ترون {A}')
        self.assertEqual(r['data']['amount'],'2')
        self.assertEqual(r['data']['asset'],'TRX')
    def test_network(self):
        self.assertEqual(b.answer('آخرین بلوک پالیگان')['data']['block_number'],100)
    def test_block(self):
        self.assertEqual(b.answer('block 90 on Polygon')['data']['transaction_count'],1)
        self.assertEqual(b.answer('block height 90 on Polygon')['tool'],'get_block')
        self.assertEqual(b.answer('block '+H+' on Polygon')['data']['block_hash'],H)
    def test_transaction(self):
        self.assertEqual(b.answer('transaction '+H+' on BSC')['tool'],'get_transaction')
        self.assertEqual(b.answer('transaction status '+H+' on BSC')['data']['receipt_status'],'0x1')
    def test_guards(self):
        for q in [f'USDT balance {A[:-1]}a',f'balance {E}',f'USDT balance {A} on Polygon',f'balance of USDC {A}',f'withdraw TRX from {A}',f'wallet history {A}',f'BTC balance {E}',f'wallet balance {A} on TRON and BSC','موجودی این کیف پول چقدر است؟']:
            self.calls.clear()
            self.assertIsNone(b.answer(q)['tool'],q)
            self.assertEqual(self.calls,[],q)
    def test_history(self):
        r=b.answer('موجودی تتر همین کیف پول چقدر است؟',[{'role':'user','content':'آدرس '+A}])
        self.assertEqual(r['tool'],'get_token_balance')
    def test_no_assistant_address(self):
        self.assertIsNone(b.answer('موجودی همین کیف پول',[{'role':'assistant','content':A}])['tool'])
    def test_followup_wallet(self):
        a2='TNUC9Qb1rRpS5CbWLmNMxXBjyFoydXjWFR'
        h=[{'role':'user','content':'موجودی تتر '+A},{'role':'assistant','content':'نتیجه'}]
        for q in ['اینم بده '+a2,a2,'this one '+a2]:
            r=b.answer(q,h)
            self.assertEqual(r['tool'],'get_token_balance',q)
            self.assertEqual(r['data']['address'],a2)
        r=b.answer('ترون هست و موجودی تتر میخوام',[{'role':'user','content':a2}])
        self.assertEqual(r['tool'],'get_token_balance')
        self.assertEqual(r['data']['address'],a2)
        self.assertIsNone(b.answer(a2)['tool'])
    def test_natural_balance_phrase(self):
        self.assertEqual(b.answer('تعداد تترهای این آدرس '+A)['tool'],'get_token_balance')
    def test_ton_word_boundary(self):
        self.assertEqual(b.chain_of('میتونم موجودی تتر رو بگیرم؟'),[])
    def test_plain_chat(self): self.assertIsNone(b.answer('سلام'))
    def test_failure_not_zero(self):
        with patch.object(b,'rpc',side_effect=OSError('secret')):
            r=b.answer(f'USDT balance {A}')
            self.assertIsNone(r['tool']);self.assertIn('does not mean the balance is zero',r['reply']);self.assertNotIn('secret',r['reply'])
    def test_wrong_chain(self):
        with patch.object(b,'rpc',return_value='0x1'):
            self.assertIsNone(b.answer(f'USDT balance {A}')['tool'])
    def test_bad_abi(self):
        with patch.object(b,'rpc',side_effect=[hex(b.CHAINS['tron'][0]),'0x']):
            self.assertIsNone(b.answer(f'USDT balance {A}')['tool'])
if __name__=='__main__': unittest.main(verbosity=2)
