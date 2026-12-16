import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from linkdrop_core import *

class V2Tests(unittest.TestCase):
    def test_types_and_services(self):
        self.assertEqual(classify('https://www.youtube.com/watch?v=123',DEFAULTS)[0],['https','web_pages','youtube'])
        self.assertEqual(classify('https://host.test/PIC.JPG?download=1#foo',DEFAULTS)[0],['https','images'])
        self.assertEqual(classify('magnet:?xt=urn:btih:abc',DEFAULTS)[0],['magnet'])
    def test_host_boundary(self):
        self.assertFalse(host_matches('notyoutube.com','youtube.com'))
        self.assertFalse(host_matches('youtube.com.evil.test','youtube.com'))
        self.assertTrue(host_matches('m.youtube.com','youtube.com'))
    def test_other_protocols(self):
        self.assertEqual(from_text('sftp://a.test/x ed2k://abc ipfs://cid'),['sftp://a.test/x','ed2k://abc','ipfs://cid'])
    def test_record_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); u='https://youtube.com/watch?v=a'
            (p/'links.txt').write_bytes(b'https://old.test')
            n,a,e=record(p,[u,u],DEFAULTS)
            self.assertEqual((n,a,e),(2,[],[])); self.assertEqual(count_links(p/'links.txt'),3)
            for cat in ['https','web_pages','youtube']:
                self.assertEqual((p/'categories'/f'{cat}.txt').read_text().splitlines(),[u,u])
            self.assertEqual(recent_links(p/'links.txt',2),[u,u])
    def test_custom_rules(self):
        rules=validate_rules([{'host':'test.com','extension':'pdf','category':'research','action':'browser'}, {'host':'test.com','category':'work','action':'program','program':'x.exe','args':['{url}']}])
        c,a=classify('https://a.test.com/x.pdf',dict(DEFAULTS,rules=rules)); self.assertEqual(c,['documents','https','research','work']); self.assertEqual(a,rules[0])
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(record(d,['https://a.test.com/x.pdf'],dict(DEFAULTS,rules=rules))[1],[])
            self.assertEqual(len(record(d,['https://a.test.com/x.pdf'],dict(DEFAULTS,rules=rules,actions=True))[1]),1)
    def test_disabled_rule(self):
        self.assertIsNone(classify('https://a.test',dict(DEFAULTS,rules=[{'host':'a.test','action':'browser','enabled':False}]))[1])
    def test_invalid_rules(self):
        for r in [{'host':'x','category':'../bad'}, {'host':'x','category':'con'}, {'action':'browser'}, {'host':'x','action':'program','program':'x.exe','args':['nothing']}]:
            with self.assertRaises(ValueError): validate_rules([r])
    def test_settings_history_and_reset(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'settings.jsonl'; append_json(p,{'total_base':12}); first=p.read_bytes(); append_json(p,{'sound':False,'total_base':20}); self.assertTrue(p.read_bytes().startswith(first))
            self.assertEqual(read_settings(p)['total_base'],20); self.assertFalse(read_settings(p)['sound']); self.assertTrue(read_settings(p)['flash'])
            with p.open('ab') as f: f.write(b'broken tail')
            append_json(p,{'opacity':75}); self.assertEqual(read_settings(p)['opacity'],75)
    def test_category_failure_preserves_master(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'categories').write_text('not a folder')
            n,a,e=record(p,['https://x.test'],DEFAULTS); self.assertEqual(n,1); self.assertTrue(e); self.assertEqual(count_links(p/'links.txt'),1)
    def test_failed_master_no_actions(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'links.txt').mkdir()
            with self.assertRaises(OSError): record(p,['https://x.test'],DEFAULTS)
            self.assertFalse((p/'categories').exists())
    def test_routing_switches(self):
        self.assertEqual(classify('https://youtube.com/a.mp4',dict(DEFAULTS,scheme=False,domains=False,split=False))[0],[])
    def test_invalid_url(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): record(d,['https://x.test\nhttps://y.test'],DEFAULTS)
            self.assertFalse((Path(d)/'links.txt').exists())
if __name__=='__main__': unittest.main()
