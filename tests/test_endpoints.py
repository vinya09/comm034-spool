from io import BytesIO
from itertools import combinations
from unittest import TestCase
from studio import Memory, app_for, OPTIONS, LIMIT


class EndpointTests(TestCase):
    def setUp(self):
        self.test = app_for(Memory()).test_client()

    def cue(self, checks, data=b"Bus. Last bus!", name="news.txt"):
        return self.test.post("/api/cue", data={
            "script": (BytesIO(data), name), "check": list(checks)})

    def test_choices(self):
        for count in range(1,4):
            for subset in combinations(OPTIONS, count):
                r = self.cue(subset)
                self.assertEqual(set(r.json["checks"]), set(subset))
        other = self.cue(OPTIONS, name="late.txt")
        self.assertEqual(other.json["source"], "Cached")
        self.assertEqual(other.json["checks"]["lengths"]["median"], 1.5)

    def test_invalid(self):
        self.assertEqual(self.cue([]).status_code, 400)
        self.assertEqual(self.cue(["unknown"]).status_code, 400)
        self.assertEqual(self.cue(OPTIONS, b"").status_code, 422)
        self.assertEqual(self.cue(OPTIONS, name="x.csv").status_code, 400)
        self.assertEqual(self.cue(OPTIONS, b"a"*(LIMIT+1)).status_code, 413)

    def test_button(self):
        self.cue(OPTIONS)
        self.assertEqual(self.test.post("/api/publish").status_code, 403)
        self.assertEqual(self.test.post("/api/publish", headers={"X-Spool":"desk"}).json["added"], 1)
        self.assertEqual(self.test.get("/api/archive").json["summary"]["words"], 3)

    def test_bindings(self):
        import function_app
        names = {f.get_function_name() for f in function_app.app.get_functions()}
        self.assertEqual(names, {"broadcast", "export_scripts"})
        from storage import Storage
        Storage("dummyspool", "local-check")
