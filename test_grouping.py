import unittest
from grouping import groups
from actions import end_group
from unittest.mock import patch
class GroupTests(unittest.TestCase):
    def test_group_identity(self):
        a=dict(pid=100,created=1,exe='/app/a',user='me',protected='')
        self.assertEqual(len(groups([a,dict(a,pid=101)])),1)
        self.assertEqual(len(groups([a,dict(a,pid=101,user='other')])),2)
        self.assertEqual(len(groups([a,dict(a,pid=101,protected='System')])),2)
    def test_protected_group(self):
        with patch('actions.protection_reason',return_value='Protected'):
            ended,failed,remaining=end_group([dict(pid=100,created=1)])
            self.assertFalse(ended); self.assertTrue(failed); self.assertFalse(remaining)
