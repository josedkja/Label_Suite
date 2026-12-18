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
        ui=MagicMock();ui.closed=False;ui.busy=False;ui.cancel.is_set.return_value=False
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

class PrinterExportSession(unittest.TestCase):
    def kit(self):
        with patch.object(sys,'path',[str(ROOT/'label_suite/printer_kit')]+sys.path):
            import PrinterKit
        return PrinterKit

    def test_export_picks_destination_in_operator_and_never_elevates(self):
        kit=self.kit()
        window=MagicMock()
        window.busy=False;window.path=None;window.checked={0}
        window.rows=[{'name':'Test Queue','version':'1'}]
        with patch.object(kit,'choose_save',return_value='chosen.zip') as choose, \
             patch.object(kit,'commit') as commit,patch.object(kit.e,'capture') as capture, \
             patch.object(kit.e,'bundle') as bundle,patch.object(kit.e,'elevate') as elevate:
            kit.Window.perform(window,'bundle')
            choose.assert_called_once()
            capture.assert_not_called()
            job=window.run.call_args.args[0]
            self.assertEqual(job(),'Saved chosen.zip')
            capture.assert_called_once();bundle.assert_called_once()
            self.assertEqual(commit.call_args.args[1],'chosen.zip')
            elevate.assert_not_called()

    def test_missing_helper_stops_before_elevation(self):
        kit=self.kit()
        window=MagicMock();window.busy=False;window.path='private.zip';window.checked={0}
        window.install_ready=False;window.install_note='IT helper required'
        window.rows=[{'name':'Test Queue','state':'Ready'}]
        with patch.object(kit.mb,'showinfo') as info,patch.object(kit.e,'elevate') as elevate:
            kit.Window.perform(window,'install')
            self.assertIn('IT helper required',info.call_args.args[1])
            window.run.assert_not_called()
            elevate.assert_not_called()

    def test_driver_export_atomic_after_copy_error(self):
        kit=self.kit()
        window=MagicMock();window.busy=False;window.path=None;window.checked={0}
        window.rows=[{'name':'Test Queue','version':'1'}]
        with patch.object(kit,'choose_save',return_value='chosen.zip'),patch.object(kit,'commit') as commit, \
             patch.object(kit.e,'capture'),patch.object(kit.e,'bundle',side_effect=PermissionError('Cannot read package')):
            kit.Window.perform(window,'bundle')
            with self.assertRaises(PermissionError):window.run.call_args.args[0]()
            commit.assert_not_called()

    def test_current_driver_manifest_required_before_import(self):
        import json,tempfile
        kit=self.kit()
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); folder=root/'1'/'driver';folder.mkdir(parents=True)
            (folder/'vendor.inf').write_text('test INF')
            (folder/'vendor.cat').write_text('test catalog')
            record=dict(id='1',name='Test Queue',driver='Test Driver',kind='kit2',inf='driver/vendor.inf')
            path=root/'PrinterKit.json'
            path.write_text(json.dumps([record]))
            with self.assertRaisesRegex(ValueError,'complete file manifest'):kit.a.read(root)
            record['driver_files']=kit.e.package_files(folder)
            path.write_text(json.dumps([record]))
            self.assertEqual(kit.a.read(root)[1][0]['inf'],'driver/vendor.inf')

    def test_existing_machine_defaults_are_restored_if_second_write_fails(self):
        import tempfile
        kit=self.kit()
        record=dict(id='1',name='Demo queue',driver='Demo driver',version='1',
                    port=dict(Name='Demo Port',Protocol=1,HostAddress='printer.example.invalid',PortNumber=9100))
        queue=dict(name=record['name'],driver=record['driver'],version='1',portname='Demo Port')
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);sub=root/'1';sub.mkdir()
            for flag in ('d','g'):(sub/f'PrintUI-{flag}.dat').write_bytes(b'demo')
            requested=[]
            def settings(row,file,flags,restore=False):
                requested.append((file.name,flags,restore))
                if restore and file.name=='PrintUI-g.dat':raise RuntimeError('Simulated Windows setting failure')
            with patch.object(kit.e,'windows',side_effect=[[queue],['Existing queue verified']]),patch.object(kit.e,'ui',side_effect=settings):
                with self.assertRaisesRegex(RuntimeError,'previous defaults'):
                    kit.e.apply(root,record,False,lambda *_:None)
            self.assertEqual(requested,[
                ('previous-d.dat','d',False),('previous-g.dat','g',False),
                ('PrintUI-d.dat','d',True),('PrintUI-g.dat','g',True),
                ('previous-d.dat','d',True),('previous-g.dat','g',True)])

    def test_unavailable_protected_helper_blocks_before_uac(self):
        kit=self.kit()
        with patch.object(kit.e,'verified_helper',side_effect=ValueError('Protected helper required')), \
             patch.object(kit.e.C,'WinDLL',create=True) as windows:
            with self.assertRaisesRegex(ValueError,'Protected helper required'):
                kit.e.elevate('install',Path('example.zip'),['1'])
            windows.assert_not_called()

    def test_uac_launch_references_only_protected_runtime_and_script(self):
        import ctypes
        kit=self.kit()
        temp=Path('Protected')
        exe=temp/'Runtime'/'pythonw.exe'
        script=temp/'label_suite'/'printer_kit'/'PrinterKit.py'
        shell=MagicMock(); kernel=MagicMock()
        recorded=[]
        def launch(info):
            i=info._obj
            recorded.append((i.verb,i.file,i.params,i.cwd))
            i.process=1
            return 1
        shell.ShellExecuteExW.side_effect=launch
        with patch.object(kit.e,'verified_helper',return_value=(temp,exe,script)), \
             patch.object(kit.e.a,'digest',return_value='0'*64), \
             patch.object(kit.e.C,'WinDLL',return_value=shell,create=True), \
             patch.object(ctypes,'windll',MagicMock(kernel32=kernel),create=True):
            kit.e.elevate('install',Path('example.zip'),['1'])
        self.assertEqual(len(recorded),1)
        verb,file,args,cwd=recorded[0]
        self.assertEqual((verb,file,cwd),('runas',str(exe),str(temp)))
        self.assertIn('-I -S -B',args)
        self.assertIn(str(script),args)

    def test_driver_export_does_not_use_protected_helper(self):
        kit=self.kit()
        with patch.object(kit.e,'verified_helper') as helper:
            with self.assertRaisesRegex(ValueError,'Only printer installation'):
                kit.e.elevate('bundle',Path('example.zip'),['1'])
            helper.assert_not_called()

    def test_user_owned_helper_is_refused_before_elevation(self):
        kit=self.kit()
        program=Path('/program')
        home=program/'helper'
        stage=home/'version'
        access=MagicMock()
        access.check.side_effect=ValueError('Writable helper')
        with patch.object(kit.guard,'helper_paths',return_value=(program,home,stage,stage/'pythonw.exe',stage/'PrinterKit.py')), \
             patch.object(kit.guard,'Access',return_value=access),patch.object(kit.guard,'plain'):
            with self.assertRaisesRegex(ValueError,'protected Printer Kit helper'):
                kit.guard.verified_helper()
        access.check.assert_called_once()


    def test_machine_install_preflights_entire_selection_before_any_changes(self):
        kit=self.kit()
        window=MagicMock()
        records=[{'name':'First'},{'name':'Second'}]
        with patch.object(kit.e,'preflight_install',side_effect=ValueError('Second queue conflicts')),patch.object(kit.e,'apply') as apply:
            with self.assertRaisesRegex(ValueError,'conflicts'):
                kit.Window.apply_many(window,Path('root'),records,False)
            apply.assert_not_called()

    def test_failed_machine_install_stops_before_the_next_queue(self):
        kit=self.kit()
        window=MagicMock()
        records=[{'name':'First'},{'name':'Second'}]
        with patch.object(kit.e,'preflight_install'),patch.object(kit.e,'apply',side_effect=OSError('Simulated printer failure')) as apply:
            with self.assertRaisesRegex(RuntimeError,'Not attempted: Second'):
                kit.Window.apply_many(window,Path('root'),records,False)
            self.assertEqual(apply.call_count,1)

    def test_new_unused_queue_is_rolled_back_without_removing_shared_objects(self):
        import tempfile
        kit=self.kit()
        record=dict(id='1',name='Demo queue',driver='Demo driver',version='1',
            port=dict(Name='Demo Port',Protocol=1,HostAddress='printer.example.invalid',PortNumber=9100))
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);sub=root/'1';sub.mkdir()
            for flag in ('d','g'):(sub/f'PrintUI-{flag}.dat').write_bytes(b'demo')
            created=MagicMock();created.remove_if_unused.return_value=True
            with patch.object(kit.e,'windows',side_effect=[[],[{'queue':created,'driver_added':True,'port_added':True}]]),                  patch.object(kit.e,'ui',side_effect=RuntimeError('Simulated defaults failure')):
                with self.assertRaisesRegex(RuntimeError,'new unused queue was removed'):
                    kit.e.apply(root,record,False,lambda *_:None)
                created.remove_if_unused.assert_called_once()
                created.close.assert_called_once()
