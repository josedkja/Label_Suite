import sys
from pathlib import Path
import unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.setup import replacement_lock,SetupNeedsAttention
from label_suite.installer_ui import outcome_state

class InstallerActions(unittest.TestCase):
    def test_busy_application_prevents_file_replacement(self):
        lock=Mock();lock.acquire.return_value=False;replaced=False
        with patch('label_suite.setup.Mutex',return_value=lock),self.assertRaises(SetupNeedsAttention):
            with replacement_lock(Mock()):replaced=True
        self.assertFalse(replaced);lock.acquire.assert_called_once_with(30000);lock.close.assert_called_once()
    def test_application_lock_held_until_replacement_finishes(self):
        lock=Mock();lock.acquire.return_value=True
        with patch('label_suite.setup.Mutex',return_value=lock):
            with replacement_lock(Mock()):lock.close.assert_not_called()
        lock.close.assert_called_once()
    def test_lock_released_after_failed_replacement(self):
        lock=Mock();lock.acquire.return_value=True
        with patch('label_suite.setup.Mutex',return_value=lock),self.assertRaises(OSError):
            with replacement_lock(Mock()):raise OSError()
        lock.close.assert_called_once()
    def test_final_result_distinguishes_success_attention_and_failure(self):
        self.assertEqual(outcome_state('done','Installed')[0],'Successful')
        self.assertEqual(outcome_state('attention','App still open')[0],'Needs attention')
        self.assertEqual(outcome_state('done','Removal helper started.')[0],'Needs attention')
        self.assertEqual(outcome_state('failed','Failed')[0],'Failed')
