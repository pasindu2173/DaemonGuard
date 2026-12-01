import unittest
from unittest.mock import patch
from engine import classify
from collector import Collector
from actions import protection_reason
import os,time, tempfile
from pathlib import Path
import database

class Tests(unittest.TestCase):
    @patch('engine.protection_reason',return_value='')
    def test_scores(self,_):
        row=dict(pid=100,created=1,ram_mb=1000,samples=[20,20,20])
        self.assertEqual(classify(row,10000)['score'],100)
        row.update(ram_mb=0,samples=[0,0,0]); self.assertEqual(classify(row,10000)['score'],0)
        row['samples']=[20]; self.assertIsNone(classify(row,10000)['score'])
    def test_own_pid(self): self.assertTrue(protection_reason(os.getpid(),0))
    def test_collector(self):
        c=Collector(); c.sample(); time.sleep(.1); rows,m=c.sample(); self.assertTrue(rows); self.assertTrue(0<=m['cpu']<=100)
    def test_database(self):
        with tempfile.TemporaryDirectory() as d,patch.object(database,'DB',Path(d)/'test.db'):
            database.init_db(); database.log(dict(cpu=20,ram=30),[],70); self.assertEqual(database.history()[0][1:3],(20,30))
if __name__=='__main__': unittest.main()
