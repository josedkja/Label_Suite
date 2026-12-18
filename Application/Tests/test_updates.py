import hashlib
import io
import json
from pathlib import Path
import stat
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import updates as u

class Updates(unittest.TestCase):
    def setUp(self):
        marker=patch('label_suite.maintenance.data_path',side_effect=lambda name:u.data_path(name));marker.start();self.addCleanup(marker.stop)
    def release(self,number=None):
        if number is None:
            major,minor,patch=u.version(u.VERSION);number=f'{major}.{minor}.{patch+1}'
        name=f'Label-Suite-{number}-Full-Windows-x64.zip';tag='v'+number
        return {'draft':False,'prerelease':False,'tag_name':tag,'assets':[{'name':name,'size':4,'digest':'sha256:'+'a'*64,'browser_download_url':f'https://github.com/{u.REPOSITORY}/releases/download/{tag}/{name}'}]}
    def source(self,root,number='3.0.16'):
        files={name:b'fixture' for name in u.REQUIRED}
        for name,data in files.items():p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        (root/'MANIFEST.json').write_text(json.dumps({'version':number,'files':{name:hashlib.sha256(data).hexdigest() for name,data in files.items()}}))
    def archive(self,root,path):
        with zipfile.ZipFile(path,'w') as z:
            z.writestr('Label-Suite/Label_Suite_Installer.cmd',b'@echo off\r\n')
            for p in root.rglob('*'):
                if p.is_file():z.write(p,'Label-Suite/Application/'+p.relative_to(root).as_posix())
    def test_new_version_selected_and_older_current_rejected(self):
        self.assertEqual(u.release_info(self.release(),'3.0.15').number,self.release()['tag_name'][1:])
        self.assertIsNone(u.release_info(self.release('3.0.15'),'3.0.15'));self.assertIsNone(u.release_info(self.release('3.0.14'),'3.0.15'))
    def test_preview_and_draft_cannot_update(self):
        for field in ('draft','prerelease'):
            obj=self.release();obj[field]=True
            with self.subTest(field=field),self.assertRaises(u.UpdateError):u.release_info(obj)
    def test_full_digest_and_correct_repo_asset_required(self):
        for field,value in [('digest',None),('digest','sha256:bad'),('size',u.MAX_ZIP+1),('browser_download_url','https://github.com/other/repo/installer.zip'),('name','Source.zip')]:
            obj=self.release();obj['assets'][0][field]=value
            with self.subTest(field=field),self.assertRaises(u.UpdateError):u.release_info(obj)
    def test_foreign_redirect_http_and_credentials_rejected(self):
        for value in ('http://github.com/x','https://github.com.evil.example/x','https://user:pass'+'@github.com/x','https://github.com:444/x','file:///C:/x','https://'+'.'.join(['127','0','0','1'])+'/x'):
            with self.subTest(value=value),self.assertRaises(u.UpdateError):u.allowed_url(value)
        with self.assertRaises(u.UpdateError):u.allowed_url('https://api.github.com/repos/other/repo/releases/latest',True)
    def test_nonstable_tag_blocked(self):
        for tag in ('main','v3.0.16-rc1','3.0','../../x'):
            obj=self.release();obj['tag_name']=tag
            with self.assertRaises(u.UpdateError):u.release_info(obj)
    def test_malicious_windows_and_zip_paths(self):
        for name in ('../x','/x','Label-Suite/../x','Label-Suite/C:/x','Label-Suite/a\\x','Label-Suite/CON.txt','Label-Suite/a.','Label-Suite/a '):
            with self.subTest(name=name),self.assertRaises(u.UpdateError):u.safe_name(name)
    def test_good_archive_and_tampered_file(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);source=base/'source';source.mkdir();self.source(source);archive=base/'app.zip';self.archive(source,archive)
            self.assertTrue((u.unpack(archive,base/'good','3.0.16')/'Runtime/pythonw.exe').exists())
            (source/'app.pyw').write_bytes(b'tampered');self.archive(source,archive)
            with self.assertRaises(u.UpdateError):u.unpack(archive,base/'bad','3.0.16')
            self.assertFalse((base/'bad').exists())
    def test_duplicate_case_and_symlink_zip_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder)
            for mode in ('case','link'):
                archive=base/(mode+'.zip')
                with zipfile.ZipFile(archive,'w') as z:
                    if mode=='case':z.writestr('Label-Suite/Application/app.pyw',b'1');z.writestr('Label-Suite/Application/APP.pyw',b'2')
                    else:
                        info=zipfile.ZipInfo('Label-Suite/Application/link');info.external_attr=(stat.S_IFLNK|0o777)<<16;z.writestr(info,b'outside')
                with self.assertRaises(u.UpdateError):u.unpack(archive,base/mode,'3.0.16')
    def test_download_hash_failure_preserves_existing_app(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);installed=base/'installed';installed.write_bytes(b'old')
            release=u.Release('3.0.16','app.zip','https://github.com/x','0'*64,4)
            with patch.object(u,'data_path',side_effect=lambda name:base/name),patch.object(u,'connect',return_value=io.BytesIO(b'data')):
                with self.assertRaises(u.UpdateError):u.download(release)
            self.assertEqual(installed.read_bytes(),b'old');self.assertEqual(list((base/'Updates').iterdir()),[])
    def test_cancel_download_never_installs(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);cancel=threading.Event();cancel.set();release=u.Release('3.0.16','app.zip','https://github.com/x','0'*64,4)
            with patch.object(u,'data_path',side_effect=lambda name:base/name),patch.object(u,'connect',return_value=io.BytesIO(b'data')),self.assertRaises(u.UpdateError):u.download(release,cancel=cancel)
    def test_download_success_verifies_and_extracts(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);source=base/'source';source.mkdir();self.source(source);archive=base/'source.zip';self.archive(source,archive);raw=archive.read_bytes()
            release=u.Release('3.0.16','app.zip','https://github.com/x',hashlib.sha256(raw).hexdigest(),len(raw))
            with patch.object(u,'data_path',side_effect=lambda name:base/name),patch.object(u,'connect',return_value=io.BytesIO(raw)):
                app=u.download(release);self.assertTrue((app/'install.pyw').exists())
    def test_recovery_copy_and_integrity_check(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);source=base/'source';source.mkdir();self.source(source,'3.0.14');(source/'INSTALL-ID').write_text('current-instance')
            with patch.object(u,'data_path',side_effect=lambda name:base/'data'/name):
                saved=u.snapshot(source);self.assertEqual(u.previous(),(saved,'3.0.14'));self.assertTrue((saved.parent/'Restore_Label_Suite.cmd').exists());self.assertFalse((saved/'INSTALL-ID').exists())
                (saved/'app.pyw').write_bytes(b'tampered')
                with self.assertRaises(u.UpdateError):u.previous()
    def test_recovery_marker_cannot_target_other_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);marker=base/'Recovery/previous.json';marker.parent.mkdir();marker.write_text(json.dumps({'folder':str(base/'other/Application'),'version':'3.0.14'}))
            with patch.object(u,'data_path',side_effect=lambda name:base/name),self.assertRaises(u.UpdateError):u.previous()
    def test_regular_process_launcher_uses_no_elevation_or_shell(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(u.subprocess,'CREATE_NO_WINDOW',0,create=True),patch.object(u.subprocess,'Popen') as launch:
            self.source(Path(folder));u.launch(Path(folder));args,kwargs=launch.call_args;self.assertEqual(args[0][1:3],['-I','-B']);self.assertNotIn('shell',kwargs)
    def test_redacted_update_error_does_not_log_url_or_credentials(self):
        from label_suite.security import event
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);event(root,'update_failed',error=OSError('https://user:password@example.com/private'))
            text=''.join(p.read_text() for p in root.glob('*.jsonl'));self.assertNotIn('password',text);self.assertNotIn('example.com',text)

def directory_link(link):
    """Exercise real reparse points even without Windows symlink privilege."""
    import os, subprocess
    if link.name not in ('Layouts','linked'):
        raise ValueError('Unexpected test fixture name')
    target=link.parent/'target'
    target.mkdir()
    try:
        link.symlink_to(target,target_is_directory=True)
    except OSError as exc:
        if getattr(exc,'winerror',None)!=1314:
            raise
        cmd=Path(os.environ['SystemRoot'])/'System32'/'cmd.exe'
        subprocess.run([str(cmd),'/d','/v:off','/c','mklink','/J',link.name,'target'],
                       cwd=link.parent,check=True,capture_output=True,timeout=15)
        if not link.is_junction() or not link.samefile(target):
            raise AssertionError('Directory junction creation failed')
