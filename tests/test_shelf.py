from unittest import TestCase
from index import Memory, resolve
from shelf import transfer, report


class ShelfTests(TestCase):
    def test_incremental_reporting(self):
        s = Memory()
        self.assertEqual(report(s)["summary"]["scripts"], 0)
        resolve(s, b"Rain. The rain falls.", "one")
        self.assertEqual(transfer(s, "Button")["added"], 1)
        resolve(s, b"Rain. The rain falls.", "two")
        resolve(s, b"Rain again.", "three")
        self.assertEqual(transfer(s, "Timer")["added"], 1)
        self.assertEqual(transfer(s, "Timer")["added"], 0)
        view = report(s)
        self.assertEqual(view["summary"]["mean"], 2)
        self.assertEqual(view["summary"]["words"], 6)
        self.assertEqual(view["parts"], 2)
        self.assertEqual(view["words"][0], {"label":"rain","uses":3,"coverage":2})
        with self.assertRaises(TimeoutError):
            transfer(s, "Button")

    def test_catalogue_conflict(self):
        class Conflict(Memory):
            fail = True

            def put(self, path, body, tag=None):
                if path == "manifest.json" and self.fail:
                    self.fail = False
                    return False
                return super().put(path, body, tag)

        s = Conflict()
        resolve(s, b"One two.", "demo")
        transfer(s, "Timer")
        self.assertEqual(report(s)["summary"]["scripts"], 1)
