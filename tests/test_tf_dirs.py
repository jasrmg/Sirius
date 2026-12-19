import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tf_dirs import find_dirs, main


def touch(root, relative):
    path = Path(root, relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("")
    

class FindDirsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def test_finds_a_folder_with_terraform_files(self):
        touch(self.root, "modules/resource_group/main.tf")
        self.assertEqual(find_dirs(self.root), ["modules/resource_group"])

    def test_counts_a_folder_once_however_many_files_it_has(self):
        touch(self.root, "modules/network/main.tf")
        touch(self.root, "modules/network/variables.tf")
        self.assertEqual(find_dirs(self.root), ["modules/network"])
    
    def test_ignores_folders_without_terraform_files(self):
        touch(self.root, "docs/notes.md")
        touch(self.root, "modules/network/tests/network.tftest.hcl")
        self.assertEqual(find_dirs(self.root), [])

    def test_skips_hidden_folder(self):
        touch(self.root, ".terraform/modules/vnet/main.tf")
        touch(self.root, ".cache/extra/extra.tf")
        self.assertEqual(find_dirs(self.root), [])

    def test_the_root_folder_is_a_dot(self):
        touch(self.root, "main.tf")
        self.assertEqual(find_dirs(self.root), ["."])
    
    def test_result_is_sorted(self):
        touch(self.root, "platform/prod/main.tf")
        touch(self.root, "platform/dev/main.tf")
        touch(self.root, "modules/network/main.tf")
        self.assertEqual(
            find_dirs(self.root),
            ["modules/network", "platform/dev", "platform/prod"],
        )
    
    def test_main_prints_a_json_list(self):
        touch(self.root, "modules/network/main.tf")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--root", self.root]), 0)
        self.assertEqual(json.loads(out.getvalue()), ["modules/network"])

if __name__ == "__main__":
    unittest.main()