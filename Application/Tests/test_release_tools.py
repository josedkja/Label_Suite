import ast
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import VERSION

APP=Path(__file__).absolute().parents[1]
def tool(name):
    spec=importlib.util.spec_from_file_location(name,APP/'Tools'/name);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

class Publishing(unittest.TestCase):
    def test_app_builder_and_publisher_use_same_version(self):
        self.assertEqual(tool('build_bundle.py').VERSION,VERSION)
        self.assertEqual(tool('github_build.py').source_version(),VERSION)
        self.assertEqual(tool('github_publish.py').get_version(),VERSION)
    def test_publisher_refuses_local_execution_without_workflow_token(self):
        with patch.dict('os.environ',{},clear=True),self.assertRaises(SystemExit):tool('github_publish.py').main()
    def test_ci_bootstrap_refuses_desktop_execution(self):
        with patch.dict('os.environ',{},clear=True),self.assertRaises(SystemExit):tool('github_build.py').main()
