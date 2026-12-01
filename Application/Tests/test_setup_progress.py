import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import VERSION
from label_suite.setup import verify_package

class SetupProgress(unittest.TestCase):
    def package(self,root):
        files={'first.txt':b'first','second.txt':b'second'}
        for name,data in files.items():(root/name).write_bytes(data)
        (root/'MANIFEST.json').write_text(json.dumps({'version':VERSION,'files':{n:hashlib.sha256(d).hexdigest() for n,d in files.items()}}))
    def test_verification_progress_reaches_completion(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.package(root);seen=[]
            with patch('label_suite.setup.tree',side_effect=lambda p:p),patch('label_suite.setup.local',side_effect=lambda p:p):verify_package(root,seen.append)
            self.assertEqual(seen,[0.5,1.0])
    def test_corruption_does_not_report_completion(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.package(root);(root/'second.txt').write_bytes(b'corrupt');seen=[]
            with patch('label_suite.setup.tree',side_effect=lambda p:p),patch('label_suite.setup.local',side_effect=lambda p:p),self.assertRaises(ValueError):verify_package(root,seen.append)
            self.assertNotIn(1.0,seen)
