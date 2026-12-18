from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import unittest
from unittest.mock import patch,MagicMock
from label_suite import printer_settings as panel,release_policy as policy
ROOT=Path(__file__).resolve().parents[1]
class PrinterSettings(unittest.TestCase):
    def test_routes(self):
        with patch.object(panel.subprocess,'Popen') as run:
            for mode in ('install','export'):
                panel.launch(ROOT,mode)
                args=run.call_args.args[0]
                self.assertEqual(args[1:3],['-I','-B'])
                self.assertEqual(args[-1],'--'+mode)
                self.assertFalse(run.call_args.kwargs['shell'])
            with self.assertRaises(ValueError):panel.launch(ROOT,'arbitrary')
            self.assertEqual(run.call_count,2)

    def test_no_legacy_scripts(self):
        self.assertFalse(any(Path(name).suffix.lower() in {'.ps1','.vbs'} for name in policy.SOURCE_FILES))
        self.assertIn('label_suite/printer_kit/native.py',policy.SOURCE_FILES)

    def test_wait_for_kit(self):
        from label_suite.update_ui import UpdatePanel
        ui=MagicMock()
        ui.suite.printer_kit_process.poll.return_value=None
        UpdatePanel.handoff(ui)
        ui.worker.assert_not_called()
        ui.suite.printer_kit_process.poll.return_value=0
        ui.suite.busy=False
        UpdatePanel.handoff(ui)
        ui.worker.assert_called_once()

    def test_refresh_on_return(self):
        owner=MagicMock();refresh=MagicMock()
        with patch.object(panel,'tk'),patch.object(panel,'ttk') as ui,patch.object(panel,'launch') as run:
            proc=run.return_value
            proc.poll.side_effect=[None,0]
            panel.printer_panel(MagicMock(),owner,ROOT,refresh)
            buttons=ui.Button.call_args_list
            self.assertEqual([b.kwargs['text'] for b in buttons],['Install printers','Export printers'])
            buttons[0].kwargs['command']()
            run.assert_called_once_with(ROOT,'install')
            _,wait,child=owner.after.call_args.args
            wait(child);refresh.assert_not_called()
            wait(child);refresh.assert_called_once()

class NativePrinterKit(unittest.TestCase):
    def test_port_and_driver_layout(self):
        import ctypes, os
        with patch.object(sys,'path',[str(ROOT/'label_suite/printer_kit')]+sys.path):
            import native as n
            if ctypes.sizeof(ctypes.c_void_p)==8:
                self.assertEqual(n.SIZE(n.Driver),200)
                self.assertEqual(n.Driver.inf.offset,160)
                self.assertEqual(n.SIZE(n.Queue),136)
            if os.name=='nt':
                self.assertEqual(n.SIZE(n.Port),964)
                self.assertTrue(n.spool.EnumPrinterDriversW)
                self.assertTrue(n.setup.SetupGetInfPublishedNameW)

    def test_existing_port_conflict(self):
        with patch.object(sys,'path',[str(ROOT/'label_suite/printer_kit')]+sys.path):
            import native as n
            config=dict(Name='Test',Protocol=2,PortNumber=515,HostAddress='printer.example.invalid',Queue='BINARY_P1',ByteCount=False,SNMPEnabled=False)
            with patch.object(n,'port',return_value=config):
                self.assertTrue(n.ensure_port(config,False))
                with self.assertRaises(ValueError):n.ensure_port(dict(config,Queue='other'),True)
