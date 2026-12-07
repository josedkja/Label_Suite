from pathlib import Path
import sys,unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import setup

class SetupWaitTests(unittest.TestCase):
    def test_wait_is_visible_then_lock_acquired_and_released(self):
        lock=Mock();lock.acquire.side_effect=[False,True];notify=Mock()
        with patch.object(setup,'Mutex',return_value=lock),patch.object(setup.time,'sleep') as sleep:
            with setup.setup_lock(Mock(),notify):pass
        notify.assert_called_once();self.assertIn('Waiting',notify.call_args.args[0]);sleep.assert_called_once_with(.25);lock.close.assert_called_once()
    def test_timeout_is_actionable_and_still_releases_handle(self):
        lock=Mock();lock.acquire.return_value=False;notify=Mock()
        with patch.object(setup,'Mutex',return_value=lock),self.assertRaises(setup.SetupNeedsAttention) as error:
            with setup.setup_lock(Mock(),notify,seconds=0):self.fail('No install may start')
        self.assertIn('Close other installer',str(error.exception));lock.close.assert_called_once()
