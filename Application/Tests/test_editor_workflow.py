"""Regression checks for QR controls, saved data and current-batch column matching."""
from dataclasses import replace
from pathlib import Path
import sys,tempfile,unittest,json
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import qr_layout as q,saved_layouts as saved,updates
from label_suite.qr_layout_ui import InlineQR
from label_suite.mail_batch_ui import MailingBatch
from label_suite.mail_import import FamilyLabel,Table
from label_suite.deployment import deploy
import test_updates

class QRControls(unittest.TestCase):
    def test_group_alignment_translates_all_items_without_collapsing(self):
        for stock in ('2 x 1 in','4 x 6 in'):
            boxes=q.defaults(stock,2)
            for index in (0,1):
                for action in ('left','center','right','top','middle','bottom','both'):
                    with self.subTest(stock=stock,index=index,action=action):
                        moved=q.align_selection(boxes,f'{index}:title',action,stock,2,True)
                        chosen=[(a,b) for a,b in zip(boxes,moved) if a.key.startswith(f'{index}:')]
                        dx=chosen[0][1].x-chosen[0][0].x;dy=chosen[0][1].y-chosen[0][0].y
                        for a,b in chosen:self.assertAlmostEqual(b.x-a.x,dx);self.assertAlmostEqual(b.y-a.y,dy)
                        for a,b in zip(boxes,moved):
                            if not a.key.startswith(f'{index}:'):self.assertEqual(a,b)
                        self.assertEqual(tuple(moved),q.validate(stock,2,moved))
    def test_center_dot_centers_selected_group_in_its_own_half(self):
        for stock in ('2 x 1 in','4 x 6 in'):
            for count in (1,2):
                for index in range(count):
                    boxes=q.align_selection(q.defaults(stock,count),f'{index}:qr','both',stock,count,True)
                    group=[b for b in boxes if b.key.startswith(f'{index}:')]
                    cx=(min(b.x for b in group)+max(b.x+b.w for b in group))/2
                    cy=(min(b.y for b in group)+max(b.y+b.h for b in group))/2
                    self.assertAlmostEqual(cx,(index+.5)/count if stock=='2 x 1 in' else .5)
                    self.assertAlmostEqual(cy,.5 if stock=='2 x 1 in' else (index+.5)/count)
    def test_single_item_alignment_leaves_other_items_unchanged(self):
        boxes=q.defaults('2 x 1 in',2)
        moved=q.align_selection(boxes,'1:date','both','2 x 1 in',2)
        for a,b in zip(boxes,moved):
            if a.key=='1:date':self.assertAlmostEqual(b.x+b.w/2,.75);self.assertAlmostEqual(b.y+b.h/2,.5)
            else:self.assertEqual(a,b)
    def test_alignment_rejects_items_too_large_for_their_half(self):
        boxes=list(q.defaults('2 x 1 in',2));boxes[1]=replace(boxes[1],x=0,w=.9)
        with self.assertRaisesRegex(ValueError,'width'):q.align_selection(boxes,'0:title','center','2 x 1 in',2,True)
    def test_keyboard_arrows_shift_and_text_entry_isolation(self):
        canvas=Mock();ui=SimpleNamespace(canvas=canvas,suite=SimpleNamespace(busy=False,current='QR Generator'),nudge=Mock())
        for key,step,expected in (('Left',0,(-1,0)),('Right',1,(10,0)),('Up',0,(0,-1)),('Down',1,(0,10))):
            self.assertEqual(InlineQR.keyboard_move(ui,SimpleNamespace(widget=canvas,keysym=key,state=step)),'break');ui.nudge.assert_called_with(*expected)
        ui.nudge.reset_mock()
        for widget,key,state in ((Mock(),'Left',0),(canvas,'a',0),(canvas,'Left',4),(canvas,'Right',8)):
            self.assertIsNone(InlineQR.keyboard_move(ui,SimpleNamespace(widget=widget,keysym=key,state=state)))
        ui.nudge.assert_not_called()
    def test_nudge_uses_source_pixels_and_preserves_group_offsets(self):
        boxes=q.defaults('2 x 1 in',2)
        ui=SimpleNamespace(boxes=list(boxes),suite=SimpleNamespace(busy=False),stock=Mock(),selected=Mock(),move_group=Mock(),remember=Mock(),notify=Mock(),canvas=Mock())
        ui.stock.get.return_value='2 x 1 in';ui.selected.get.return_value='0:qr';ui.move_group.get.return_value=True
        InlineQR.nudge(ui,1,0)
        for a,b in zip(boxes[:3],ui.boxes[:3]):self.assertAlmostEqual(b.x-a.x,1/406);self.assertAlmostEqual(b.y,a.y)
        self.assertEqual(tuple(ui.boxes[3:]),boxes[3:])

class LayoutLibrary(unittest.TestCase):
    def test_named_catalog_and_geometry_only_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);boxes=list(q.defaults('2 x 1 in',2));boxes[1]=replace(boxes[1],font=12)
            path=saved.save(root,'Office layout','2 x 1 in',2,boxes)
            self.assertEqual(path,root/'Layouts/QR/Office layout.json');self.assertEqual(saved.catalog(root),((path,'2 x 1 in',2),))
            self.assertEqual(saved.load(path),('2 x 1 in',2,tuple(boxes)))
            self.assertEqual(set(json.loads(path.read_bytes())),{'format','version','stock','count','items'})
    def test_unsafe_template_names_are_rejected(self):
        for name in ('../x','a/b','a\\b','CON','nul.any','COM1','https://x','x:stream','bad*name','x'*81,'name.',''):
            with self.subTest(name=name),self.assertRaises(ValueError):saved.filename(name)
    def test_template_count_size_and_link_limits(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);saved.save(root,'One','2 x 1 in',1,q.defaults('2 x 1 in'))
            with patch.object(saved,'MAX_LAYOUTS',1),self.assertRaises(ValueError):saved.save(root,'Two','2 x 1 in',1,q.defaults('2 x 1 in'))
            (root/'Layouts/QR/One.json').write_bytes(b'x'*(q.MAX_TEMPLATE+1))
            with self.assertRaises(ValueError):saved.catalog(root)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'Layouts').symlink_to(root,target_is_directory=True)
            with self.assertRaises(ValueError):saved.user_files(root)
    def test_installed_verification_exempts_only_bounded_layout_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);test_updates.Updates().source(root);saved.save(root,'One','2 x 1 in',1,q.defaults('2 x 1 in'))
            with self.assertRaises(updates.UpdateError):updates.verify_application(root,'3.0.16')
            updates.verify_application(root,'3.0.16',allow_layouts=True)
            (root/'app.pyw').write_text('tampered')
            with self.assertRaises(updates.UpdateError):updates.verify_application(root,'3.0.16',allow_layouts=True)
    def test_arbitrary_files_are_not_exempted_as_layout_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);test_updates.Updates().source(root);saved.save(root,'One','2 x 1 in',1,q.defaults('2 x 1 in'))
            (root/'Layouts/QR/extra.py').write_text('pass')
            with self.assertRaises(ValueError):updates.verify_application(root,'3.0.16',allow_layouts=True)
    def test_update_and_removal_retention_merge_user_layouts(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);old=base/'old';new=base/'new';retained=base/'retained';old.mkdir();new.mkdir()
            first=saved.save(old,'User layout','2 x 1 in',1,q.defaults('2 x 1 in'))
            saved.preserve(old,retained);saved.preserve(retained,new)
            self.assertEqual(saved.catalog(new)[0][0].read_bytes(),first.read_bytes())
            (old/'Layouts/QR/User layout.json').write_bytes(q.dump_template('4 x 6 in',2,q.defaults('4 x 6 in',2)))
            saved.preserve(old,new);self.assertEqual(saved.catalog(new)[0][1:],('4 x 6 in',2))
    def test_recovery_package_excludes_user_layouts_and_stays_verifiable(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);old=base/'installed';old.mkdir();test_updates.Updates().source(old)
            saved.save(old,'Private layout name','2 x 1 in',1,q.defaults('2 x 1 in'))
            with patch.object(updates,'data_path',side_effect=lambda name:base/'data'/name),patch('label_suite.maintenance.mark'):
                recovered=updates.snapshot(old)
            self.assertFalse((recovered/'Layouts').exists());updates.verify_application(recovered,'3.0.16');self.assertTrue((old/'Layouts/QR/Private layout name.json').exists())
    def test_failed_deployment_restores_original_layout_files(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);old=base/'installed';stage=base/'stage';old.mkdir();stage.mkdir()
            path=saved.save(old,'Original','2 x 1 in',1,q.defaults('2 x 1 in'));raw=path.read_bytes();saved.preserve(old,stage)
            with self.assertRaises(OSError):deploy(stage,old,lambda:(_ for _ in ()).throw(OSError()),lambda:None)
            self.assertEqual(path.read_bytes(),raw)
    def test_release_manifests_cannot_include_user_layouts(self):
        import hashlib
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);test_updates.Updates().source(root);path=saved.save(root,'Private','2 x 1 in',1,q.defaults('2 x 1 in'))
            manifest=json.loads((root/'MANIFEST.json').read_text());manifest['files'][path.relative_to(root).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest();(root/'MANIFEST.json').write_text(json.dumps(manifest))
            with self.assertRaises(updates.UpdateError):updates.verify_application(root,'3.0.16',allow_layouts=True)

class MailingWorkflow(unittest.TestCase):
    def test_column_options_reuses_current_table_without_file_picker(self):
        table=Table(('Last_Name','Address'),(('Example','1 Example Way'),),(2,))
        ui=SimpleNamespace(loading=False,suite=SimpleNamespace(busy=False,root=Mock()),source=('old.csv',(),table),mapping_dialog=Mock())
        with patch('label_suite.mail_batch_ui.filedialog.askopenfilename') as picker:MailingBatch.column_options(ui)
        picker.assert_not_called();ui.mapping_dialog.assert_called_once_with('old.csv',(),table,manual=True)
    def test_column_options_requires_a_batch_and_respects_busy_state(self):
        ui=SimpleNamespace(loading=False,suite=SimpleNamespace(busy=False,root=Mock()),source=None,mapping_dialog=Mock())
        with patch('label_suite.mail_batch_ui.messagebox.showinfo') as info:MailingBatch.column_options(ui);info.assert_called_once()
        ui.suite.busy=True;MailingBatch.column_options(ui);ui.mapping_dialog.assert_not_called()
    def test_excluded_row_stays_red_after_toggle_edit_and_refresh(self):
        batch=object.__new__(MailingBatch);record=FamilyLabel(2,'Example','1 Example Way','','Town','NY','01234');batch.records=[record];batch.selected=0;batch.suite=SimpleNamespace(busy=False);batch.view=Mock();batch.style=Mock();batch.summary=Mock();batch.changed=Mock();batch.included=Mock();batch.included.get.return_value=False
        batch.toggle();self.assertEqual(batch.view.item.call_args.kwargs['tags'],('excluded',));self.assertEqual(batch.row_values(record)[-1],'Excluded');self.assertEqual(batch.style.map.call_args.kwargs['foreground'],[('selected','#b42318')])
        batch.sync=False;batch.fields={key:Mock() for key in ('last_name','address','line2','city','state','zip')}
        for key,var in batch.fields.items():var.get.return_value=getattr(record,key)
        batch.edited();self.assertEqual(batch.view.item.call_args.kwargs['tags'],('excluded',))
        batch.view.get_children.return_value=[];batch.refresh();self.assertEqual(batch.view.insert.call_args.kwargs['tags'],('excluded',))
        batch.included.get.return_value=True;batch.toggle();self.assertEqual(batch.view.item.call_args.kwargs['tags'],('ready',))
    def test_clearing_batch_releases_cached_source_and_disables_matching(self):
        batch=object.__new__(MailingBatch);batch.suite=SimpleNamespace(busy=False);batch.source=('old.csv',(),object());batch.mapping={'last_name':'Name'};batch.mapping_button=Mock();batch.refresh=Mock();batch.changed=Mock();batch.fields={}
        batch.clear();self.assertIsNone(batch.source);self.assertIsNone(batch.mapping);batch.mapping_button.configure.assert_called_once_with(state='disabled')

if __name__=='__main__':unittest.main()
