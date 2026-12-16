import codecs
import tempfile
import unittest
from pathlib import Path
from linkdrop_core import DEFAULTS, append_links, append_json, record, read_settings
from linkdrop_export import *

class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.base=Path(self.tmp.name)
        self.master=self.base/'links.txt'
        self.a='https://example.com/A.pdf?x=1'; self.b='https://youtu.be/video'; self.c='https://example.com/A.pdf?x=2'
    def seed(self):
        append_links(self.master,[self.a]); s1=new_session(self.base); append_links(self.master,[self.a,self.b]); index_batch(self.base,s1,1,[self.a,self.b],'drop')
        s2=new_session(self.base); append_links(self.master,[self.c,self.a]); index_batch(self.base,s2,3,[self.c,self.a],'clipboard')
        return s1,s2
    def test_sessions_and_legacy(self):
        s1,s2=self.seed(); records,sessions,w=load_records(self.base)
        self.assertEqual(w,0); self.assertEqual(len(sessions),2)
        self.assertEqual([r['session'] for r in records],[None,s1,s1,s2,s2]); self.assertEqual(filter_records(records,DEFAULTS,session=s2),[self.c,self.a])
        self.assertEqual(filter_records(records,DEFAULTS,session='unassigned'),[self.a]); self.assertEqual(filter_records(records,DEFAULTS,source='clipboard'),[self.c,self.a])
    def test_filter_category_disabled_in_settings(self):
        self.seed(); r,_,_=load_records(self.base)
        self.assertEqual(filter_records(r,dict(DEFAULTS,split=False),category='documents'),[self.a,self.a,self.c,self.a]); self.assertEqual(filter_records(r,DEFAULTS,category='youtube'),[self.b])
    def test_combined_filters(self):
        _,s=self.seed(); r,_,_=load_records(self.base)
        self.assertEqual(filter_records(r,DEFAULTS,session=s,scheme='HTTPS',host='example.com',extension='.PDF',syntax=r'\?x=2$',regex=True),[self.c]); self.assertEqual(filter_records(r,DEFAULTS,host='ample.com'),[])
    def test_case_and_regex_error(self):
        self.seed(); r,_,_=load_records(self.base)
        self.assertEqual(len(filter_records(r,DEFAULTS,syntax='a.pdf')),4); self.assertEqual(filter_records(r,DEFAULTS,syntax='a.pdf',case_sensitive=True),[])
        with self.assertRaises(re.error): filter_records(r,DEFAULTS,syntax='[',regex=True)
    def test_dedup_exact_order(self):
        values=[self.a,self.c,self.a,self.b,self.c]; self.assertEqual(deduplicate(values,'keep'),values); self.assertEqual(deduplicate(values,'unique'),[self.a,self.c,self.b]); self.assertEqual(deduplicate(values,'singletons'),[self.b])
        self.assertEqual(deduplicate([self.a,self.a.lower()],'unique'),[self.a,self.a.lower()])
    def test_routing_dedup_keeps_master(self):
        cfg=dict(DEFAULTS,dedup_routing=True,actions=True,rules=[{'host':'example.com','action':'browser'}]); record(self.base,[self.a],cfg)
        n,a,e=record(self.base,[self.a,self.c,self.c],cfg); self.assertEqual(n,3); self.assertEqual(len(a),1); self.assertFalse(e)
        self.assertEqual(read_master(self.master),[self.a,self.a,self.c,self.c]); self.assertEqual(read_master(self.base/'categories'/'documents.txt'),[self.a,self.c])
        record(self.base,[self.a],dict(cfg,dedup_routing=False)); self.assertEqual(read_master(self.base/'categories'/'documents.txt'),[self.a,self.c,self.a])
    def test_dedup_setting_persists(self):
        path=self.base/'settings.jsonl'; append_json(path,{'dedup_routing':True}); self.assertTrue(read_settings(path)['dedup_routing'])
    def test_mismatched_journal(self):
        s=new_session(self.base); append_links(self.master,[self.a]); index_batch(self.base,s,0,[self.b],'drop')
        r,_,w=load_records(self.base); self.assertEqual(w,1); self.assertIsNone(r[0]['session'])
    def test_overlapping_journal(self):
        s=new_session(self.base); append_links(self.master,[self.a]); index_batch(self.base,s,0,[self.a],'drop'); index_batch(self.base,s,0,[self.a],'manual')
        r,_,w=load_records(self.base); self.assertEqual(w,1); self.assertEqual(r[0]['source'],'drop')
    def test_create_no_overwrite(self):
        path=self.base/'new.txt'; self.assertEqual(export_new(path,[self.a,self.a]),2); before=path.read_bytes()
        with self.assertRaises(FileExistsError): export_new(path,[self.b])
        self.assertEqual(path.read_bytes(),before)
    def test_append_without_final_newline(self):
        path=self.base/'old.txt'; path.write_bytes(b'Existing text'); before=path.read_bytes(); self.assertEqual(export_append(path,[self.a,self.b]),2)
        self.assertEqual(path.read_bytes(),before+b'\r\n'+(self.a+'\r\n'+self.b+'\r\n').encode())
    def test_append_preserve_utf16(self):
        path=self.base/'old.txt'; before=codecs.BOM_UTF16_LE+'old\n'.encode('utf-16-le'); path.write_bytes(before); export_append(path,[self.a]); self.assertEqual(path.read_bytes(),before+(self.a+'\n').encode('utf-16-le'))
    def test_append_skip_existing(self):
        path=self.base/'old.txt'; export_new(path,[self.a]); self.assertEqual(export_append(path,[self.a,self.b,self.b],True),2); self.assertEqual(read_master(path),[self.a,self.b,self.b])
    def test_unsupported_encoding_unchanged(self):
        path=self.base/'old.txt'; before=b'\xff\x00\x99'; path.write_bytes(before)
        with self.assertRaises(ValueError): export_append(path,[self.a])
        self.assertEqual(path.read_bytes(),before)
    def test_internal_destinations_protected(self):
        for name in ('links.txt',JOURNAL,'linkdrop_settings.jsonl','actions.jsonl'):
            with self.assertRaises(ValueError): validate_destination(self.base/name,self.base)
        self.assertEqual(validate_destination(self.base/'export.txt',self.base),self.base/'export.txt')
    def test_both_outputs_master_unchanged(self):
        self.seed(); before=self.master.read_bytes(); r,_,_=load_records(self.base); out=deduplicate(filter_records(r,DEFAULTS,category='documents'),'unique'); p=self.base/'a.txt'; q=self.base/'b.txt'; q.write_text('existing')
        export_new(p,out); export_append(q,out); self.assertEqual(read_master(p),[self.a,self.c]); self.assertEqual(read_master(q),[self.a,self.c]); self.assertEqual(self.master.read_bytes(),before)
    def test_no_empty_export(self):
        p=self.base/'empty.txt'; self.assertEqual(export_new(p,[]),0); self.assertFalse(p.exists())
if __name__=='__main__': unittest.main()
