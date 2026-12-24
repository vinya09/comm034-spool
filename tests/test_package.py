from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile
import importlib.util
from pathlib import Path
from unittest.mock import patch


class PackageTest(TestCase):
    def test_host_can_read_release(self):
        script = Path(__file__).resolve().parents[1]/"infra"/"send.py"
        spec = importlib.util.spec_from_file_location("publish", script)
        module = importlib.util.module_from_spec(spec)
        with patch.dict("os.environ", {"SPOOL_"+k:"local" for k in
                ("SITE", "SUB", "GROUP", "BUILD")}):
            spec.loader.exec_module(module)
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr(module.package_entry("host.json"), b"{}")
        with ZipFile(buf) as z:
            item = z.getinfo("host.json")
            self.assertEqual(item.create_system, 3)
            self.assertEqual(item.external_attr >> 16, 0o100644)
