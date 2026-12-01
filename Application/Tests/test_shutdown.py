import sys
from pathlib import Path
import unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.setup import closed_application,SetupNeedsAttention
from label_suite.app_shutdown import installed_runtime,ShutdownBlocked

class Shutdown(unittest.TestCase):
    def test_only_installed_private_runtime_matches(self):
        base=Path('/local/Label Suite')
        self.assertTrue(installed_runtime(base/'Runtime/pythonw.exe',base))
        self.assertFalse(installed_runtime(Path('/other/Runtime/pythonw.exe'),base))
        self.assertFalse(installed_runtime(base/'Runtime/pythonw.exe.other',base))
    def fixtures(self):
        api=Mock();api.check.side_effect=lambda value:value;windows=Mock();windows.request.return_value=1
        lock=Mock();lock.acquire.return_value=True
        return api,windows,lock
    def test_wait_for_exit_precedes_copy_and_lock_spans_copy(self):
        api,windows,lock=self.fixtures();trace=[]
        windows.request.side_effect=lambda:trace.append('request') or 1
        windows.wait.side_effect=lambda seconds:trace.append('exited')
        with patch('label_suite.setup.ClosingWindows',return_value=windows),patch('label_suite.setup.Mutex',return_value=lock):
            with closed_application(api,Path('/local'),lambda text:None):
                trace.append('copy');lock.close.assert_not_called()
        self.assertEqual(trace,['request','exited','copy']);windows.close.assert_called_once();lock.close.assert_called_once();api.SetEvent.assert_called_once()
    def test_exit_timeout_never_enters_copy(self):
        api,windows,lock=self.fixtures();windows.wait.side_effect=ShutdownBlocked('Still open.');copied=False
        with patch('label_suite.setup.ClosingWindows',return_value=windows),patch('label_suite.setup.Mutex',return_value=lock),self.assertRaises(SetupNeedsAttention):
            with closed_application(api,Path('/local'),lambda text:None):copied=True
        self.assertFalse(copied);windows.close.assert_called_once();lock.close.assert_called_once()
    def test_failed_close_request_does_not_copy_or_acquire_lock(self):
        api,windows,lock=self.fixtures();windows.request.side_effect=ShutdownBlocked('Close failed.')
        with patch('label_suite.setup.ClosingWindows',return_value=windows),patch('label_suite.setup.Mutex',return_value=lock),self.assertRaises(SetupNeedsAttention):
            with closed_application(api,Path('/local'),lambda text:None):self.fail('Must not copy')
        lock.acquire.assert_not_called();windows.close.assert_called_once()
