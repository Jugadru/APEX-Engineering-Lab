import json, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
from engineering_lab import planner_evidence_chunks as e
from engineering_lab import registry as reg

class TestChunks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'report'
        self.report={'cases':{f'case{i}':{'timeline':['x'*8000]*80,'status':'FAIL'} for i in range(5)},'promotion':'NOT_AUTHORIZED'}
    def write(self): return e.write(self.root,self.report)
    def test_original_limit_rejects(self):
        with self.assertRaisesRegex(ValueError,'record too large'): reg.publish_once(self.root,self.report)
    def test_lossless(self):
        m=self.write();self.assertGreater(m['bytes'],e.LIMIT);self.assertEqual(e.restore(self.root),reg.canonical(self.report)+b'\n')
    def test_per_file_limit(self):
        self.write();self.assertTrue(all(p.stat().st_size<=e.LIMIT for p in self.root.iterdir()))
    def test_no_overwrite(self):
        self.write();before=e.restore(self.root)
        with self.assertRaises(FileExistsError):self.write()
        self.assertEqual(before,e.restore(self.root))
    def test_tamper(self):
        self.write();p=self.root/'part-000000.json';p.write_bytes(p.read_bytes()+b' ')
        with self.assertRaisesRegex(ValueError,'part hash'):e.restore(self.root)
    def test_missing(self):
        self.write();(self.root/'part-000000.json').unlink()
        with self.assertRaises(ValueError):e.restore(self.root)
    def test_extra(self):
        self.write();(self.root/'unexpected').touch()
        with self.assertRaises(ValueError):e.restore(self.root)
    def test_symlink(self):
        self.write();p=self.root/'part-000000.json';q=self.root.parent/'copied';p.rename(q);p.symlink_to(q)
        with self.assertRaises(ValueError):e.restore(self.root)
    def test_reorder(self):
        self.write();p=self.root/'manifest.json';m=json.loads(p.read_bytes());m['parts'].reverse();p.write_bytes(reg.canonical(m)+b'\n')
        with self.assertRaisesRegex(ValueError,'part order'):e.restore(self.root)
    def test_total_limit(self):
        with patch.object(e,"TOTAL_LIMIT",100):
            with self.assertRaisesRegex(ValueError,"total evidence exceeds budget"): self.write()
        self.assertFalse(self.root.exists())
    def test_small(self):
        e.write(self.root,{'x':1});self.assertEqual(e.restore(self.root),b'{"x":1}\n')
    def test_determinism(self):
        a=self.write();b=e.write(self.root.parent/'other',self.report);self.assertEqual(a,b)
    def test_manifest_digest_format(self):
        self.write(); p=self.root/'manifest.json'; m=json.loads(p.read_bytes()); m['sha256']=None
        p.write_bytes(reg.canonical(m)+b'\n')
        with self.assertRaisesRegex(ValueError,'manifest hash'): e.restore(self.root)
    def test_noncanonical_manifest(self):
        self.write(); p=self.root/'manifest.json'; p.write_bytes(p.read_bytes()+b' ')
        with self.assertRaisesRegex(ValueError,'manifest canonical parity'): e.restore(self.root)
    def test_incomplete_publish(self):
        with patch.object(reg,'publish_once',side_effect=OSError('simulated interruption')):
            with self.assertRaises(OSError): self.write()
        self.assertFalse((self.root/'manifest.json').exists())
        with self.assertRaises(ValueError): e.restore(self.root)
if __name__=='__main__':unittest.main()
