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
        for q in [f'USDT balance {A[:-1]}a',f'balance {E}',f'USDT balance {A} on Polygon',f'balance of USDC {A}',f'withdraw TRX from {A}',f'wallet history {A}',f'ETH balance {E}',f'wallet balance {A} on TRON and BSC','موجودی این کیف پول چقدر است؟']:
            self.calls.clear()
            self.assertIsNone(b.answer(q)['tool'],q)
            self.assertEqual(self.calls,[],q)
    def test_history(self):
        r=b.answer('موجودی تتر همین کیف پول چقدر است؟',[{'role':'user','content':'آدرس '+A}])
        self.assertEqual(r['tool'],'get_token_balance')
    def test_no_assistant_address(self):
        self.assertIsNone(b.answer('موجودی همین کیف پول',[{'role':'assistant','content':A}])['tool'])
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
