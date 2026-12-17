import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from importlib import metadata
from thor_studio.dependency_gate import validate_incremental
class DependencyTests(unittest.TestCase):
    def check(self,old,new,version):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a=p/"old.txt";b=p/"new.txt"
            a.write_bytes(old.encode());b.write_bytes(new.encode())
            with patch("thor_studio.dependency_gate.metadata.version",side_effect=version):
                return validate_incremental(a,b)
    def test_line_endings(self):
        self.assertEqual(self.check("modelscope>=1.15.0\n","modelscope>=1.15.0\r\n",lambda n:self.fail(n)),[])
    def test_new_dependency_satisfied(self):
        self.assertEqual(self.check("requests>=2\n","requests>=2\npillow>=10\n",lambda n:"13.0")[0]["installed"],"13.0")
    def test_incompatible(self):
        with self.assertRaisesRegex(RuntimeError,"incompatible"):
            self.check("","pillow>=10\n",lambda n:"9.0")
    def test_missing(self):
        with self.assertRaisesRegex(RuntimeError,"missing"):
            self.check("","pillow>=10\n",lambda n:(_ for _ in ()).throw(metadata.PackageNotFoundError(n)))
    def test_unverified_direct_reference(self):
        with self.assertRaisesRegex(RuntimeError,"provenance"):
            self.check("","x @ https://example.invalid/x.whl",lambda n:"1")
    def test_inactive_marker(self):
        self.assertEqual(self.check("","x; python_version<'1'",lambda n:self.fail(n)),[])
