from pathlib import Path
from unittest import TestCase
import copydesk as c


class CopyTests(TestCase):
    def test_unicode(self):
        result = c.analyse("Dr. Jo’s 2.5-mile race?! We cheer. We cheer…".encode())
        self.assertEqual(result["starts"], [["we", 2], ["dr", 1]])
        self.assertIn(["jo's", 1], result["words"])
        self.assertNotIn(["we", 2], result["words"])
        self.assertEqual(result["lines"], 3)
        self.assertEqual(len(c.STOP), 127)

    def test_moments(self):
        s = c.analyse(b"Rain. The rain falls!")["lengths"]
        self.assertEqual((s["mean"], s["median"], s["sd"]), (2, 2, 1))
        self.assertEqual((s["at"], s["peak"]), (2, 3))
        self.assertEqual(s["distribution"], [[1, 1], [3, 1]])

    def test_limits_and_ties(self):
        r = c.analyse("".join(f"Clip{i}." for i in range(72)).encode())
        self.assertEqual(r["starts"][-1], ["clip29", 1])
        self.assertEqual(r["words"][-1], ["clip49", 1])

    def test_path_functions(self):
        f = Path(__file__).resolve().parents[1]/"air"/"Ferry.txt"
        self.assertEqual(c.word_frequency(f)[0], ["ferry", 2])
        self.assertEqual(c.sentence_starts(f)[0], ["the", 2])
        self.assertEqual(c.sentence_lengths(f)["peak"], 7)

    def test_rejection(self):
        for raw in (b"   ...?", b"\xff", b"nul\0", b"x"*130):
            with self.assertRaises(ValueError):
                c.analyse(raw)
