"""The deployment may replace empty, matching placeholders only."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch


class StopAfterSettings(Exception):
    pass


class SettingsTests(unittest.TestCase):
    def call_release(self, conn):
        script = Path(__file__).resolve().parents[1] / "infra" / "send.py"
        spec = importlib.util.spec_from_file_location("release", script)
        module = importlib.util.module_from_spec(spec)
        names = ("AzureWebJobsStorage", "DEPLOYMENT_STORAGE_CONNECTION_STRING")
        calls = []

        def cli(*args, **kwargs):
            if args[0] == "account":
                return {"tenantId": "test", "id": "test"}
            if args[3] == "list":
                return [{"name": "SPOOL_ACCOUNT", "value": "studio"}] + [
                    {"name": n, "value": conn} for n in names]
            calls.append(args)
            raise StopAfterSettings

        with patch.dict("os.environ", {"SPOOL_"+k: "test" for k in
                        ("SITE", "GROUP", "BUILD", "TENANT", "SUB")}):
            spec.loader.exec_module(module)
            module.cli = cli
            try:
                module.main()
            except StopAfterSettings:
                self.assertEqual(calls[0][3], "delete")
                self.assertEqual(calls[0][-2:], names)
                return True
        return False

    template = ("DefaultEndpointsProtocol=https;AccountName=studio;"
                "AccountKey=;EndpointSuffix=core.windows.net")

    def test_empty_matching_placeholders(self):
        self.assertTrue(self.call_release(self.template))

    def test_stop_on_populated_or_foreign_settings(self):
        for conn in (self.template.replace("studio", "foreign"),
                     self.template.replace("Key=;", "Key=example;"),
                     self.template + ";Other=value",
                     self.template.replace("https", "http")):
            with self.subTest(setting=conn), self.assertRaises(SystemExit):
                self.call_release(conn)
