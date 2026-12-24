from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch
from index import Memory, resolve, analyse


class IndexTest(TestCase):
    def test_race(self):
        s = Memory()
        raw = b"Ships sail. A gull calls."*400
        with patch("index.analyse", wraps=analyse) as scan:
            with ThreadPoolExecutor(10) as ex:
                results = list(ex.map(lambda i: resolve(s, raw, str(i)), range(36)))
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(sum(r[2]=="New" for r in results), 1)
        self.assertEqual(s.finished(), [sha256(raw).hexdigest()])
        self.assertTrue(all(r[1]==results[0][1] for r in results))

    def test_reclaim(self):
        s = Memory()
        key = sha256(b"Sky").hexdigest()
        s.write(key, dict(Ready=False, Until=0), None)
        old = s.read(key)[1]
        self.assertEqual(resolve(s, b"Sky", "new")[2], "New")
        self.assertFalse(s.write(key, {}, old))
        self.assertEqual(resolve(s, b"Sky", "old")[2], "Cached")
        self.assertEqual(s.read(key)[0]["Original"], "new")

    def test_invalid(self):
        s = Memory()
        with self.assertRaises(ValueError):
            resolve(s, b".", "blank")
        self.assertEqual(s.finished(), [])
