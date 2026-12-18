import base64,hashlib,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).absolute().parents[2]));sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from publisher_app import source_sync as s,publish
import test_publisher as fixtures

class SourceTests(fixtures.RuntimeFixture,unittest.TestCase):
    def test_source_excludes_runtime_and_updates_readme_version(self):
        with tempfile.TemporaryDirectory() as folder:
            package=fixtures.PublisherTests().package(Path(folder));files=s.source_files(package)
            self.assertFalse(any(n.startswith('Application/Runtime/') for n in files));self.assertNotIn('Application/MANIFEST.json',files)
            self.assertIn('README.md',files);self.assertIn(package.number.encode(),files['README.md']);self.assertIn('Application/app.pyw',files)
            self.assertFalse(any(n.startswith('.github/') for n in files))
            marker=json.loads(files[s.MARKER]);self.assertNotIn(s.MARKER,marker['files']);self.assertTrue(all(hashlib.sha256(files[n]).hexdigest()==d for n,d in marker['files'].items()))
    def client(self,marker=None,race=False):
        client=Mock();calls=[];heads=0
        def request(method,url,payload=None,binary=False):
            nonlocal heads
            calls.append((method,url,payload))
            if '/git/ref/heads/' in url:
                heads+=1;return {'object':{'sha':('f' if race and heads>1 else 'a')*40}}
            if '/git/commits/' in url:return {'tree':{'sha':'b'*40}}
            if '/git/trees/' in url:return {'truncated':False,'tree':[{'path':'unrelated.txt','sha':'c'*40}]+([{'path':s.MARKER,'sha':'d'*40}] if marker is not None else [])}
            if '/git/blobs/' in url:return {'encoding':'base64','size':len(marker),'content':base64.b64encode(marker).decode()}
            if url.endswith('/git/blobs'):return {'sha':'c'*40}
            if url.endswith('/git/trees'):return {'sha':'e'*40}
            if url.endswith('/git/commits'):return {'sha':'f'*40}
            if '/git/refs/heads/' in url:return {'object':{'sha':'f'*40}}
            raise AssertionError(url)
        client.request=request;return client,calls
    def test_normal_commit_preserves_unrelated_and_does_not_force(self):
        with tempfile.TemporaryDirectory() as folder:
            package=fixtures.PublisherTests().package(Path(folder));client,calls=self.client()
            self.assertEqual(s.sync(client,package,{'default_branch':'main'},Mock(),Mock()),'f'*40)
            tree=next(payload for method,url,payload in calls if method=='POST' and url.endswith('/git/trees'))
            self.assertEqual(tree['base_tree'],'b'*40);self.assertFalse(any(e['path']=='unrelated.txt' for e in tree['tree']))
            ref=calls[-1];self.assertFalse(ref[2]['force'])
    def test_concurrent_commit_never_updates_branch(self):
        with tempfile.TemporaryDirectory() as folder:
            package=fixtures.PublisherTests().package(Path(folder));client,calls=self.client(race=True)
            with self.assertRaises(publish.PublishError):s.sync(client,package,{'default_branch':'main'},Mock(),Mock())
            self.assertFalse(any(m=='PATCH' for m,u,p in calls))
    def test_manifest_cannot_delete_unrelated_or_workflow_files(self):
        marker=json.dumps({'format':1,'files':{'.github/workflows/release.yml':'a'*64}}).encode()
        with tempfile.TemporaryDirectory() as folder:
            package=fixtures.PublisherTests().package(Path(folder));client,calls=self.client(marker=marker)
            with self.assertRaises(publish.PublishError):s.sync(client,package,{'default_branch':'main'},Mock(),Mock())
            self.assertFalse(any(m in ('PATCH','POST') for m,u,p in calls))

    def test_modified_package_never_becomes_repository_source(self):
        with tempfile.TemporaryDirectory() as folder:
            package=fixtures.PublisherTests().package(Path(folder));package.path.write_bytes(b'changed')
            with self.assertRaises(publish.PublishError):s.source_files(package)
