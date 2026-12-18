from pathlib import Path
import queue,sys,threading,unittest
from types import SimpleNamespace
from unittest.mock import Mock,MagicMock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.update_ui import UpdatePanel
from label_suite import VERSION

class PanelTests(unittest.TestCase):
    def panel(self):
        ui=SimpleNamespace(closed=False,busy=False,visible=False,release=None,package=None,cancel=threading.Event(),append=Mock(),bar=MagicMock(),worker=Mock(),apply=Mock(),suite=SimpleNamespace(busy=False,close=Mock()),events=queue.Queue(),parent=Mock(),poll_job=None,poll=Mock())
        return ui
    def test_open_checks_once_and_click_again_can_recheck(self):
        ui=self.panel();UpdatePanel.on_open(ui);self.assertTrue(ui.visible);ui.worker.assert_called_once()
        UpdatePanel.on_open(ui);self.assertEqual(ui.worker.call_count,1)
        UpdatePanel.on_open(ui,force=True);self.assertEqual(ui.worker.call_count,2)
        ui.busy=True;UpdatePanel.on_open(ui,force=True);self.assertEqual(ui.worker.call_count,2)
    def test_up_to_date_disables_update(self):
        ui=self.panel();ui.events.put(('checked',None));UpdatePanel.poll(ui)
        ui.apply.configure.assert_called_with(state='disabled');self.assertIn(VERSION,ui.append.call_args.args[0]);self.assertIn('up to date',ui.append.call_args.args[0])
    def test_new_release_enables_single_action(self):
        ui=self.panel();release=SimpleNamespace(number='9.0.0');ui.events.put(('checked',release));UpdatePanel.poll(ui)
        self.assertIs(ui.release,release);ui.apply.configure.assert_called_with(state='normal');self.assertIn('9.0.0',ui.append.call_args.args[0])
    def test_check_failure_never_claims_up_to_date(self):
        ui=self.panel();ui.events.put(('error','Network unavailable'));UpdatePanel.poll(ui)
        self.assertEqual(ui.append.call_args.args[0],'Network unavailable');ui.apply.configure.assert_called_with(state='disabled')
    def test_closed_panel_cancels_download_and_does_not_reopen(self):
        ui=self.panel();event=SimpleNamespace(widget=ui.parent);UpdatePanel.destroyed(ui,event)
        self.assertTrue(ui.closed);self.assertTrue(ui.cancel.is_set());start=Mock();ui.events.put(('prepared',start));UpdatePanel.poll(ui);start.assert_not_called();ui.suite.close.assert_not_called()
    def test_verified_package_handoff_finishes_before_closing(self):
        ui=self.panel();ui.package=Path('package');ui.release=SimpleNamespace(number='9.0.0')
        UpdatePanel.handoff(ui);self.assertEqual(ui.worker.call_args.args[1],'prepared');ui.suite.close.assert_not_called()
        start=Mock();ui.events.put(('prepared',start));UpdatePanel.poll(ui);start.assert_called_once();ui.suite.close.assert_called_once();ui.parent.after.assert_not_called()


    def test_draft_prompt_cancel_keeps_download_without_launching(self):
        ui=self.panel();ui.package=Path('package');ui.release=SimpleNamespace(number='9.0.0')
        ui.suite.has_unsaved_labels=Mock(return_value=True)
        start=Mock();ui.events.put(('prepared',start))
        with patch('label_suite.update_ui.messagebox.askyesno',return_value=False):
            UpdatePanel.poll(ui)
        start.assert_not_called()
        self.assertEqual(ui.package,Path('package'))


    def test_reopening_updates_does_not_redownload_waiting_package(self):
        ui=self.panel();ui.package=Path('verified');ui.release=SimpleNamespace(number='9.0.0')
        UpdatePanel.on_open(ui)
        self.assertEqual(ui.package,Path('verified'))
        ui.worker.assert_not_called()
        ui.apply.configure.assert_called_with(state='normal')

    def test_new_draft_prompt_can_close_settings_without_launching(self):
        ui=self.panel();ui.suite.has_unsaved_labels=Mock(return_value=True)
        start=Mock();ui.events.put(('prepared',start))
        def close(*args,**kwargs):
            UpdatePanel.destroyed(ui,SimpleNamespace(widget=ui.parent))
            return True
        with patch('label_suite.update_ui.messagebox.askyesno',side_effect=close):UpdatePanel.poll(ui)
        start.assert_not_called();ui.suite.close.assert_not_called()

    def test_update_does_not_start_if_printing_began_during_verification(self):
        ui=self.panel();ui.suite.busy=True
        start=Mock();ui.events.put(('prepared',start))
        UpdatePanel.poll(ui)
        start.assert_not_called();ui.suite.close.assert_not_called()
        ui.apply.configure.assert_called_with(state='normal')
