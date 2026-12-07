import json,os,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import VERSION
from label_suite import maintenance as m
from label_suite.ui_helpers import AutoScrollbar

class ScrollDouble:
    def __init__(self,manager):self.manager=manager;self.shown=True
    def winfo_manager(self):return self.manager if self.shown else ''
    def pack_info(self):return {'side':'right','fill':'y'}
    def grid_remove(self):self.shown=False
    def grid(self):self.shown=True
    def pack_forget(self):self.shown=False
    def pack(self,**kw):self.shown=True

class CleanupUI(unittest.TestCase):
    def test_scrollbars_hide_and_restore_grid_and_pack(self):
        with patch('tkinter.ttk.Scrollbar.set'):
            for manager in ('grid','pack'):
                widget=ScrollDouble(manager)
                # Bind method as a non-native test double.
                # super() requires an actual instance, so use an uninitialized subclass.
                native=object.__new__(AutoScrollbar)
                for name in ('winfo_manager','pack_info','grid_remove','grid','pack_forget','pack'):setattr(native,name,getattr(widget,name))
                AutoScrollbar.set(native,'0','1');self.assertFalse(widget.shown)
                AutoScrollbar.set(native,'0','.5');self.assertTrue(widget.shown)
                AutoScrollbar.set(native,'0','1');self.assertFalse(widget.shown)
    def test_pending_install_blocks_healthy_status(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'INSTALL-ID').write_text('a'*32)
            (root/'VerifiedInstall.json').write_text(json.dumps({'version':VERSION,'install_id':'a'*32}))
            with patch.object(m,'installed_root',return_value=root),patch.object(m,'data_path',side_effect=lambda name='':root/name):
                self.assertTrue(m.healthy_install());(root/'PendingInstall.json').write_text('{}');self.assertFalse(m.healthy_install())
    def test_success_confirmation_clears_only_new_committed_install(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'INSTALL-ID').write_text('a'*32);pending=root/'PendingInstall.json'
            lock=Mock();lock.acquire.return_value=True
            with patch.object(m,'installed_root',return_value=root),patch.object(m,'data_path',side_effect=lambda name='':root/name),patch.object(m,'API'),patch.object(m,'Mutex',return_value=lock),patch('label_suite.updates.verify_application'):
                pending.write_text(json.dumps({'version':VERSION,'token':'b'*32,'initial_id':'a'*32,'state':'installing'}))
                self.assertTrue(m.confirm_install(root));self.assertTrue(pending.exists());self.assertFalse(m.healthy_install())
                pending.write_text(json.dumps({'version':VERSION,'token':'b'*32,'initial_id':'c'*32,'committed_id':'a'*32,'state':'committed'}))
                self.assertTrue(m.confirm_install(root));self.assertFalse(pending.exists());self.assertTrue(m.healthy_install())
    def test_completed_update_filter_preserves_newer_pending_download(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);p=root/'Package/Label-Suite/Application';p.mkdir(parents=True)
            (p/'MANIFEST.json').write_text(json.dumps({'version':'99.0.0'}));self.assertFalse(m.completed_update(root))
            (p/'MANIFEST.json').write_text(json.dumps({'version':VERSION}));self.assertTrue(m.completed_update(root))
    def test_successful_policy_can_remove_recent_owned_cache_but_keep_active(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);first=root/('a'*32);second=root/('b'*32)
            for p in (first,second):p.mkdir();(p/m.MARKER).write_text('owned')
            self.assertEqual(m.prune_cache(root,[],retain=0,min_age=0,active=lambda p:p==first),1)
            self.assertTrue(first.exists());self.assertFalse(second.exists())
    def test_legacy_log_cleanup_keeps_current_diagnostics_and_inventory(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'Logs').mkdir();(root/'Logs/old.log').write_text('old');(root/'Logs/keep.json').write_text('{}');(root/'Diagnostics').mkdir();(root/'Diagnostics/events.jsonl').write_text('{}')
            with patch.object(m,'data_path',side_effect=lambda name='':root/name):m.clear_legacy_logs()
            self.assertFalse((root/'Logs/old.log').exists());self.assertTrue((root/'Logs/keep.json').exists());self.assertTrue((root/'Diagnostics/events.jsonl').exists())
