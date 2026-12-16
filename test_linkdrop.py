import tempfile
import unittest
from pathlib import Path
from linkdrop_core import from_text, from_lines, from_html, append_links, shortcut_url

class Tests(unittest.TestCase):
    def test_duplicates(self):
        self.assertEqual(from_text('https://a.test/x https://a.test/x'), ['https://a.test/x']*2)
    def test_html(self):
        self.assertEqual(from_html('<a href="https://a.test/?a=1&amp;b=2">link</a><a href="https://a.test/?a=1&amp;b=2">link</a>'), ['https://a.test/?a=1&b=2']*2)
    def test_lines(self):
        self.assertEqual(from_lines('# comment\r\nhttps://a.test/x\r\nftp://b.test'), ['https://a.test/x','ftp://b.test'])
    def test_append(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'links.txt'
            p.write_bytes(b'https://old.test')
            append_links(p, ['https://new.test']*2)
            append_links(p, ['https://new.test'])
            self.assertEqual(p.read_bytes(), b'https://old.test\r\n'+b'https://new.test\r\n'*3)
    def test_shortcut(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'a.url'
            p.write_bytes('[InternetShortcut]\r\nURL=https://a.test/\r\n'.encode('utf-16'))
            self.assertEqual(shortcut_url(p), 'https://a.test/')

if __name__ == '__main__':
    unittest.main()
