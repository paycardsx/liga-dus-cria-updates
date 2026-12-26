import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("editor", ROOT / "editor_liga_dus_cria.py")
editor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(editor)


class EditorTests(unittest.TestCase):
    def test_sha256(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x"
            path.write_bytes(b"abc")
            self.assertEqual(editor.sha256(path), "BA7816BF8F01CFEA414140DE5DAE2223B00361A396177A9CB410FF61F20015AD")

    def test_rejects_unrelated_bin(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.bin"
            path.write_bytes(b"not a pes texture")
            with self.assertRaises(ValueError):
                editor.validate_bin(path)

    def test_accepts_known_header_shape(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "titlePressStart_pes.bin"
            path.write_bytes(b"titlePressStart" + b"\0" * 40 + b"TXP2" + b"\0" * 40)
            editor.validate_bin(path)

    def test_version_is_1_0_4(self):
        self.assertEqual(editor.VERSION, "1.0.4")


if __name__ == "__main__":
    unittest.main()
