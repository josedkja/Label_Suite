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

    def test_setup_default_updates_both_integrated_tools(self):
        from label_suite import setup
        begin=Mock(side_effect=RuntimeError('stop after selection'))
        with patch.object(setup,'known',return_value=Path.cwd()),patch.object(setup,'prepare_working_directory'),patch.object(setup,'checked_selection',begin):
            with self.assertRaisesRegex(RuntimeError,'stop after selection'):
                setup.install(Path.cwd())
        begin.assert_called_once_with({'suite':True,'publisher':True})

    def test_background_remove_refuses_a_replaced_instance(self):
        from contextlib import nullcontext
        from tempfile import TemporaryDirectory
        from label_suite import setup
        with TemporaryDirectory() as t:
            folder=Path(t)
            root=folder/'Programs'/'DKJA'/'Label Suite'
            root.mkdir(parents=True)
            (root/'INSTALL-ID').write_text('b'*32)
            with patch.object(setup,'known',return_value=folder),patch.object(setup,'data_path',side_effect=lambda name:folder/'Data'/name), \
                 patch.object(setup,'event'),patch.object(setup,'API') as api, \
                 patch.object(setup,'setup_lock',return_value=nullcontext()),patch.object(setup,'closed_application') as close:
                with self.assertRaisesRegex(ValueError,'changed during removal'):
                    setup.remove_installation(root,'a'*32)
                close.assert_not_called()
                api.return_value.shutdown.assert_called_once()
                self.assertTrue(root.exists())

    def test_interrupted_registry_cleanup_resumes_without_reinstalling(self):
        from contextlib import nullcontext
        from tempfile import TemporaryDirectory
        from label_suite import setup
        with TemporaryDirectory() as t:
            folder=Path(t);root=folder/'Programs'/'DKJA'/'Label Suite';root.mkdir(parents=True)
            data=folder/'Data';data.mkdir();(data/'Settings.json').write_text('{}')
            instance='a'*32;(root/'INSTALL-ID').write_text(instance)
            with patch.object(setup,'known',return_value=folder),patch.object(setup,'data_path',side_effect=lambda name:data/name), \
                 patch.object(setup,'event'),patch.object(setup,'API'),patch.object(setup,'setup_lock',return_value=nullcontext()), \
                 patch.object(setup,'closed_application',return_value=nullcontext()) as close, \
                 patch.object(setup,'registry_restore',side_effect=[PermissionError(),None]) as restore:
                with self.assertRaisesRegex(SetupNeedsAttention,'Finish removal'):setup.remove_installation(root,instance)
                self.assertFalse(root.exists())
                self.assertEqual(setup.removal_instance(root),instance)
                setup.remove_installation(root,instance)
                self.assertIsNone(setup.pending_removal())
                close.assert_called_once();self.assertEqual(restore.call_count,2)
                self.assertTrue((data/'Settings.json').exists())

    def test_pending_removal_does_not_clean_registration_for_new_install(self):
        from contextlib import nullcontext
        from tempfile import TemporaryDirectory
        from label_suite import setup
        with TemporaryDirectory() as t:
            folder=Path(t);root=folder/'Programs'/'DKJA'/'Label Suite';root.mkdir(parents=True)
            (folder/'PendingRemoval.id').write_text('a'*32);(root/'INSTALL-ID').write_text('b'*32)
            with patch.object(setup,'known',return_value=folder),patch.object(setup,'data_path',side_effect=lambda name:folder/name), \
                 patch.object(setup,'event'),patch.object(setup,'API'),patch.object(setup,'setup_lock',return_value=nullcontext()), \
                 patch.object(setup,'registry_restore') as restore:
                with self.assertRaisesRegex(ValueError,'changed during removal'):setup.remove_installation(root,'a'*32)
                restore.assert_not_called();self.assertTrue(root.is_dir())

    def test_header_uses_existing_dkja_wordmark(self):
        from label_suite import installer_ui
        api=Mock()
        with patch('label_suite.windows.API',return_value=api),patch('label_suite.windows.scaled') as scaled,patch.object(installer_ui.tk,'PhotoImage') as image:
            from label_suite.windows import Pixels
            scaled.return_value=Pixels(1,1,bytes([255]*4))
            logo=installer_ui.setup_logo(Mock(),Path(__file__).absolute().parents[1])
            self.assertIs(logo,image.return_value)
            self.assertEqual(image.call_args.kwargs['format'],'PNG')
            self.assertEqual(api.load_image.call_args.args[0].name,'DKJA-Logo.jpg')
            self.assertEqual(scaled.call_args.args[2:],(204,43))
            api.shutdown.assert_called_once()

    def test_failed_wordmark_load_does_not_prevent_setup(self):
        from label_suite import installer_ui
        api=Mock()
        api.load_image.side_effect=OSError('Cannot read wordmark')
        with patch('label_suite.windows.API',return_value=api):
            self.assertIsNone(installer_ui.setup_logo(Mock(),Path(__file__).absolute().parents[1]))
            api.shutdown.assert_called_once()

    def test_wordmark_uses_transparent_paper_and_retains_blue_ink(self):
        from label_suite.installer_ui import wordmark_png
        from label_suite.windows import Pixels
        import struct,zlib
        paper=bytes((253,255,255,255))
        ink=bytes((43,10,10,255))
        png=wordmark_png(Pixels(2,1,paper+ink))
        self.assertEqual(png[:8],b'\x89PNG\r\n\x1a\n')
        self.assertEqual(struct.unpack('>IIBBBBB',png[16:29]),(2,1,8,6,0,0,0))
        count=struct.unpack('>I',png[33:37])[0]
        row=zlib.decompress(png[41:41+count])
        self.assertEqual(row[:5],bytes(5)) # filter and transparent background pixel
        self.assertGreater(row[7],0) # Blue channel
        self.assertGreater(row[8],230) # Ink opacity

    def test_update_wordmark_is_centered_above_the_bar(self):
        from label_suite import installer_ui
        from types import SimpleNamespace
        header,subtitle,status,photo=Mock(),Mock(),Mock(),Mock()
        photo.width.return_value=244
        package=Path(__file__).absolute().parents[1]
        with patch.object(installer_ui,'setup_logo',return_value=photo) as logo,patch.object(installer_ui.ttk,'Label') as label:
            self.assertIs(installer_ui.update_header(header,subtitle,status,package),photo)
        logo.assert_called_once_with(header,package,(244,51))
        label.return_value.grid.assert_called_once_with(row=0,column=1,rowspan=3,sticky='e',padx=(14,0))
        status.grid.assert_called_once_with(row=2,column=0,sticky='ew',pady=(6,0))
        wrap=header.bind.call_args.args[1]
        wrap(SimpleNamespace(width=620))
        subtitle.configure.assert_called_once_with(wraplength=358)
        status.configure.assert_called_once_with(wraplength=358)

    def test_update_header_still_wraps_status_if_logo_is_unavailable(self):
        from label_suite import installer_ui
        from types import SimpleNamespace
        header,subtitle,status=Mock(),Mock(),Mock()
        with patch.object(installer_ui,'setup_logo',return_value=None),patch.object(installer_ui.ttk,'Label') as label:
            self.assertIsNone(installer_ui.update_header(header,subtitle,status,Path.cwd()))
        label.assert_not_called()
        header.bind.call_args.args[1](SimpleNamespace(width=620))
        status.configure.assert_called_once_with(wraplength=616)

    def test_setup_applies_current_label_suite_icon_to_root(self):
        from label_suite.installer_ui import set_window_icon
        from unittest.mock import call
        root=Mock();app=Path(__file__).absolute().parents[1]
        set_window_icon(root,app)
        icon=str(app/'Media'/'DKJA-Label-Suite.ico')
        self.assertEqual(root.iconbitmap.call_args_list,[call(icon),call(default=icon)])
