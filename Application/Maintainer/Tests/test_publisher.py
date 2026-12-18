import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0,str(Path(__file__).absolute().parents[2]));sys.path.insert(0,str(Path(__file__).absolute().parents[1]));from publisher_app import credentials,publish

class RuntimeFixture:
    def setUp(self):
        from label_suite import release_policy
        # Synthetic bytes cannot masquerade as an official runtime in production.
        # Only the tests replace the trusted runtime inventory with fixture hashes.
        runtime={n:hashlib.sha256(b'fixture').hexdigest() for n in publish.REQUIRED if n.startswith('Runtime/')}
        patcher=patch.object(release_policy,'trusted_runtime',return_value=runtime)
        patcher.start();self.addCleanup(patcher.stop)

class PublisherTests(RuntimeFixture,unittest.TestCase):
    def package(self,base,number='3.0.16'):
        path=base/f'Label-Suite-{number}-Full-Windows-x64.zip'
        from label_suite.release_policy import SOURCE_FILES
        root=Path(__file__).absolute().parents[2]
        files={name:(root/name).read_bytes() for name in SOURCE_FILES}
        files.update({name:b'fixture' for name in publish.REQUIRED if name.startswith('Runtime/')})
        manifest={'version':number,'files':{n:hashlib.sha256(v).hexdigest() for n,v in files.items()}}
        with zipfile.ZipFile(path,'w') as z:
            z.writestr('Label-Suite/Label_Suite_Installer.cmd',files['Tools/installer.cmd']);z.writestr('Label-Suite/Application/MANIFEST.json',json.dumps(manifest))
            for name,data in files.items():z.writestr('Label-Suite/Application/'+name,data)
        return publish.inspect_package(path)
    def test_password_derived_key_depends_on_password_and_salt(self):
        salt=b'1'*16;a=credentials.key('example-password-one',salt)
        self.assertEqual(a,credentials.key('example-password-one',salt));self.assertNotEqual(a,credentials.key('example-password-two',salt));self.assertNotEqual(a,credentials.key('example-password-one',b'2'*16))
    def test_short_password_and_wrong_token_type_rejected(self):
        with self.assertRaises(credentials.CredentialError):credentials.key('short',b'1'*16)
        for token in ('password','ghp_'+'x'*50,'github_pat_'+'x'*40+'\r\nHeader:bad'):
            with self.assertRaises(credentials.CredentialError):credentials.token_value(token)
    def test_full_package_accepted_and_source_archive_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);p=self.package(base);self.assertEqual(p.number,'3.0.16')
            source=base/'Source.zip'
            with zipfile.ZipFile(source,'w') as z:z.writestr('README.md','source')
            with self.assertRaises((ValueError,KeyError)):publish.inspect_package(source)
    def test_tampered_file_and_manifest_blocked(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);p=self.package(base)
            with zipfile.ZipFile(p.path) as z:values={n:z.read(n) for n in z.namelist()}
            values['Label-Suite/Application/app.pyw']=b'tampered'
            with zipfile.ZipFile(p.path,'w') as z:
                for n,d in values.items():z.writestr(n,d)
            with self.assertRaises(publish.PublishError):publish.inspect_package(p.path)
    def test_saved_user_layouts_cannot_be_published_even_with_valid_hashes(self):
        from label_suite import qr_layout
        with tempfile.TemporaryDirectory() as folder:
            package=self.package(Path(folder))
            with zipfile.ZipFile(package.path) as z:values={n:z.read(n) for n in z.namelist()}
            name='Layouts/QR/Private layout.json';data=qr_layout.dump_template('2 x 1 in',1,qr_layout.defaults('2 x 1 in'))
            manifest=json.loads(values['Label-Suite/Application/MANIFEST.json']);manifest['files'][name]=hashlib.sha256(data).hexdigest()
            values['Label-Suite/Application/MANIFEST.json']=json.dumps(manifest).encode();values['Label-Suite/Application/'+name]=data
            with zipfile.ZipFile(package.path,'w') as z:
                for path,raw in values.items():z.writestr(path,raw)
            with self.assertRaisesRegex(publish.PublishError,'user layouts'):publish.inspect_package(package.path)
    def test_token_cannot_follow_authenticated_redirect(self):
        with self.assertRaises(publish.PublishError):publish.NoRedirect().redirect_request(None,None,None,None,None,None)
    def test_credential_is_not_forwarded_to_foreign_repository(self):
        client=publish.GitHub('dummy')
        for address in ('http://api.github.com/repos/josedkja/Label_Suite/releases','https://evil.example/repos/josedkja/Label_Suite/releases','https://api.github.com/repos/other/repo/releases'):
            with self.assertRaises(publish.PublishError):client.request('GET',address)
    def client(self,package,bad_digest=False,existing=False,latest=None):
        calls=[];client=publish.GitHub('dummy')
        def response(method,address,payload=None,binary=False):
            calls.append((method,address))
            if address==publish.BASE+'/releases/latest':
                return None if latest is None else {'tag_name':latest,'draft':False,'prerelease':False}
            if address==publish.BASE:return {'full_name':publish.REPO,'private':False,'archived':False,'default_branch':'main'}
            if '/git/ref/tags/' in address:return None
            if '/git/ref/heads/' in address:return {'object':{'sha':'a'*40}}
            if '/git/commits/' in address:return {'tree':{'sha':'b'*40}}
            if method=='GET' and '/git/trees/' in address:return {'truncated':False,'tree':[]}
            if method=='POST' and address.endswith('/git/blobs'):return {'sha':'c'*40}
            if method=='POST' and address.endswith('/git/trees'):return {'sha':'d'*40}
            if method=='POST' and address.endswith('/git/commits'):return {'sha':'e'*40}
            if method=='PATCH' and '/git/refs/' in address:return {'object':{'sha':'e'*40}}
            if '/releases/tags/' in address:return {'id':4} if existing else None
            if method=='POST' and address.endswith('/releases'):return {'id':11,'draft':True}
            if 'uploads.github.com' in address:return {'id':12,'digest':'sha256:'+('0'*64 if bad_digest else package.digest),'size':package.size}
            if method=='PATCH':return {'id':11,'draft':False}
            raise AssertionError('Unexpected endpoint')
        client.request=response;return client,calls
    def test_success_uploads_draft_verifies_then_publishes(self):
        with tempfile.TemporaryDirectory() as folder:
            package=self.package(Path(folder));client,calls=self.client(package);url=client.publish(package)
            self.assertTrue(url.endswith('/v3.0.16'));self.assertEqual(calls[-1][0],'PATCH')
    def test_bad_server_checksum_never_publishes(self):
        with tempfile.TemporaryDirectory() as folder:
            package=self.package(Path(folder));client,calls=self.client(package,bad_digest=True)
            with self.assertRaises(publish.PublishError):client.publish(package)
            self.assertFalse(any(method=='PATCH' and '/releases/' in address for method,address in calls))
    def test_existing_version_never_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            package=self.package(Path(folder));client,calls=self.client(package,existing=True)
            with self.assertRaises(publish.PublishError):client.publish(package)
            self.assertFalse(any(method in ('POST','PATCH') for method,_ in calls))
    def test_not_newer_than_latest_stops_before_any_write(self):
        with tempfile.TemporaryDirectory() as folder:
            package=self.package(Path(folder));client,calls=self.client(package,latest='v3.0.17')
            with self.assertRaisesRegex(publish.PublishError,'must be newer'):
                client.publish(package)
            self.assertTrue(all(method=='GET' for method,_ in calls))

    def test_changed_package_blocked_before_remote_write(self):
        with tempfile.TemporaryDirectory() as folder:
            package=self.package(Path(folder));package.path.write_bytes(b'changed');client,calls=self.client(package)
            with self.assertRaises((ValueError,zipfile.BadZipFile)):client.publish(package)
            self.assertEqual(calls,[])

class EmbeddedSettingsTests(unittest.TestCase):
    def test_shared_ui_does_not_change_settings_window_or_upload(self):
        from unittest.mock import MagicMock
        from Maintainer.publisher_app import ui
        owner=MagicMock();parent=MagicMock();suite=MagicMock()
        suite.updating_kit=False
        with patch.object(ui,'ttk'),patch.object(ui,'tk'),patch.object(ui.publish,'GitHub') as github:
            panel=ui.Publisher(owner,parent=parent,suite=suite)
            owner.title.assert_not_called()
            owner.protocol.assert_not_called()
            panel.poll()
            self.assertEqual(owner.after.call_count,2)
            panel.package=MagicMock()
            with patch.object(ui.messagebox,'askyesno',return_value=False),patch.object(panel,'run') as run:
                panel.begin()
                run.assert_not_called()
            github.assert_not_called()
            panel.destroyed(MagicMock(widget=owner))
            self.assertTrue(panel.closed)
            panel.password.set.assert_called_with('')
            owner.after_cancel.assert_called_once()

    def test_standalone_has_only_one_startup_timer(self):
        from unittest.mock import MagicMock
        from Maintainer.publisher_app import ui
        owner=MagicMock()
        with patch.object(ui,'ttk'),patch.object(ui,'tk'):
            panel=ui.Publisher(owner)
            panel.poll()
            panel.poll()
            self.assertEqual([x.args[0] for x in owner.after.call_args_list],[1000,100,100,100])
