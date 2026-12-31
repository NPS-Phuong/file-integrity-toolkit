import copy, json, os, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fit.core import scan, compare, is_link, REPARSE
from fit.report import export, xml_text

class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name); self.root=self.base/"src"; self.root.mkdir(); (self.root/"a.txt").write_bytes(b"test")
        self.report=scan(self.root)
    def test_current_wrong_algorithm(self):
        report=copy.deepcopy(self.report);report["algorithm"]="MD5"
        with self.assertRaises(ValueError):compare(self.report,report)
    def test_false_complete_flags(self):
        for modifications in ({"complete":1},{"cancelled":True},{"counts":{"ok":4,"error":0,"skipped":0}},{"total_hashed_bytes":3}):
            with self.subTest(modifications=modifications):
                report=copy.deepcopy(self.report);report.update(modifications)
                with self.assertRaises(ValueError):compare(report,self.report)
    def test_incorrect_entry_types(self):
        for modifications in ({"path":"../a"},{"path":"/absolute"},{"path":None},{"sha256":"z"*64},{"size":True}):
            with self.subTest(modifications=modifications):
                report=copy.deepcopy(self.report);report["entries"][0].update(modifications)
                with self.assertRaises(ValueError):compare(report,self.report)
    def test_manifest_no_duplicate_paths(self):
        report=copy.deepcopy(self.report);report["entries"]*=2;report["counts"]["ok"]=2;report["total_hashed_bytes"]*=2
        with self.assertRaises(ValueError):compare(report,self.report)
    def test_manifest_malformed_entry(self):
        report=copy.deepcopy(self.report);report["entries"]=[None]
        with self.assertRaises(ValueError):compare(report,self.report)
    def test_export_completion_marker(self):
        out=export(self.report,self.root,self.base)
        self.assertEqual(json.loads((out/"EXPORT_COMPLETE.json").read_text()),{"export_complete":True,"scan_complete":True,"verified":False})
    def test_failed_export_no_marker(self):
        with patch("fit.report.write_xlsx",side_effect=OSError("simulated failure")):
            with self.assertRaises(OSError):export(self.report,self.root,self.base)
        outputs=list(self.base.glob("FIT-report-*"));self.assertEqual(len(outputs),1)
        self.assertFalse((outputs[0]/"EXPORT_COMPLETE.json").exists())
    def test_xlsx_literal_escape(self):
        self.assertEqual(xml_text("_x000A_"),"_x005F_x000A_")
    def test_xlsx_utf16_limit(self):
        self.assertEqual(len(xml_text("😀"*20000).encode("utf-16-le")),65532)
    def test_windows_reparse_detection(self):
        self.assertTrue(is_link(SimpleNamespace(st_mode=0o100644,st_file_attributes=REPARSE)))
    @unittest.skipIf(os.name=="nt","POSIX byte filenames only")
    def test_posix_invalid_utf8_filename(self):
        fd=os.open(os.fsencode(self.root)+b"/bad_\xff",os.O_CREAT|os.O_WRONLY,0o600);os.close(fd)
        report=scan(self.root);out=export(report,self.root,self.base)
        self.assertEqual(json.loads((out/"manifest.json").read_text()),report)
        self.assertTrue((out/"inventory.csv").exists())
if __name__=="__main__":unittest.main()
