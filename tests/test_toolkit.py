import csv, hashlib, json, os, subprocess, sys, tempfile, threading, unittest, zipfile
from pathlib import Path
from xml.etree import ElementTree
from unittest.mock import patch
from fit.core import scan, compare, hash_file
from fit.report import export, safe_csv

class ToolkitTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name)
        self.root=self.base/"input";self.root.mkdir()
        self.output=self.base/"output";self.output.mkdir()
    def put(self,name,data):
        p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);return p
    def test_known_sha256(self):
        self.put("abc.txt",b"abc")
        r=scan(self.root)
        self.assertEqual(r["entries"][0]["sha256"],"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        self.assertTrue(r["complete"])
    def test_duplicate_and_same_size_not_duplicate(self):
        self.put("a",b"abc");self.put("b",b"abc");self.put("c",b"def")
        r=scan(self.root)
        self.assertEqual(r["counts"]["ok"],3)
        self.assertEqual(r["duplicate_groups"][0]["paths"],["a","b"])
        self.assertEqual(r["duplicate_groups"][0]["logical_redundant_bytes"],3)
    def test_empty_and_unicode_files(self):
        self.put("thư mục/你好.txt",b"");self.put("trống.txt",b"")
        r=scan(self.root)
        self.assertEqual(r["duplicate_groups"][0]["logical_redundant_bytes"],0)
        self.assertEqual(r["entries"][0]["sha256"],hashlib.sha256(b"").hexdigest())
    def test_empty_folder(self):
        r=scan(self.root);self.assertTrue(r["complete"]);self.assertEqual(r["entries"],[])
    def test_large_file_streaming(self):
        b=b"xyz"*900000;self.put("large",b)
        self.assertEqual(scan(self.root)["entries"][0]["sha256"],hashlib.sha256(b).hexdigest())
    def test_source_unchanged(self):
        a=self.put("a",b"content");before=(a.read_bytes(),a.stat().st_size,a.stat().st_mtime_ns)
        export(scan(self.root),self.root,self.output)
        self.assertEqual(before,(a.read_bytes(),a.stat().st_size,a.stat().st_mtime_ns))
        self.assertEqual(list(self.root.iterdir()),[a])
    def test_symlink_skip(self):
        self.put("a",b"test")
        try:(self.root/"link").symlink_to(self.root/"a")
        except OSError:self.skipTest("Symlink creation not permitted")
        r=scan(self.root)
        self.assertEqual(r["counts"]["skipped"],1);self.assertFalse(r["complete"])
        self.assertEqual(r["counts"]["ok"],1)
    def test_directory_symlink_skip(self):
        self.put("real/a",b"a")
        try:(self.root/"loop").symlink_to(self.root,target_is_directory=True)
        except OSError:self.skipTest("Symlink creation not permitted")
        r=scan(self.root);self.assertEqual(r["counts"]["ok"],1);self.assertEqual(r["counts"]["skipped"],1)
    def test_root_symlink_rejected(self):
        link=self.base/"link"
        try:link.symlink_to(self.root,target_is_directory=True)
        except OSError:self.skipTest("Symlink creation not permitted")
        with self.assertRaises(ValueError):scan(link)
    def test_cancel(self):
        self.put("a",b"a");self.put("b",b"b")
        flag=threading.Event()
        r=scan(self.root,flag,lambda n,p:flag.set())
        self.assertTrue(r["cancelled"]);self.assertFalse(r["complete"]);self.assertEqual(r["counts"]["ok"],1)
    def test_cancel_before_scan(self):
        flag=threading.Event();flag.set()
        self.assertTrue(scan(self.root,flag)["cancelled"])
    def test_error_report(self):
        self.put("a",b"a")
        with patch("fit.core.hash_file",side_effect=PermissionError("denied")):
            r=scan(self.root)
        self.assertEqual(r["counts"]["error"],1);self.assertFalse(r["complete"])
    def test_changed_file_detection(self):
        a=self.put("a",b"old");st=a.stat();a.write_bytes(b"longer")
        with self.assertRaises(OSError):hash_file(a,st,None)
    def test_compare(self):
        self.put("a",b"a");self.put("b",b"b");self.put("c",b"c");old=scan(self.root)
        self.put("a",b"A");(self.root/"b").unlink();self.put("d",b"d")
        self.assertEqual(compare(old,scan(self.root)),{"unchanged":["c"],"changed":["a"],"missing":["b"],"new":["d"]})
    def test_reject_incomplete_baseline(self):
        r=scan(self.root);r["complete"]=False
        with self.assertRaises(ValueError):compare(r,scan(self.root))
    def test_reject_incomplete_current(self):
        current=scan(self.root);current["complete"]=False
        with self.assertRaises(ValueError):compare(scan(self.root),current)
    def test_exports(self):
        self.put("=2+2.txt",b"a");self.put("b",b"a");r=scan(self.root)
        out=export(r,self.root,self.output)
        self.assertEqual(json.loads((out/"manifest.json").read_text()),r)
        with (out/"inventory.csv").open(encoding="utf-8-sig",newline="") as f:
            records=list(csv.DictReader(f))
        self.assertEqual(records[0]["path"],"'=2+2.txt")
        self.assertTrue((out/"duplicates.csv").exists())
        with zipfile.ZipFile(out/"inventory.xlsx") as z:
            self.assertIsNone(z.testzip())
            for name in z.namelist():ElementTree.fromstring(z.read(name))
            sheet=z.read("xl/worksheets/sheet1.xml")
            self.assertIn(b"=2+2.txt",sheet);self.assertNotIn(b"<f>",sheet)
    def test_output_inside_source_rejected(self):
        with self.assertRaises(ValueError):export(scan(self.root),self.root,self.root)
        nested=self.root/"nested";nested.mkdir()
        with self.assertRaises(ValueError):export(scan(self.root),self.root,nested)
    def test_reports_never_overwrite(self):
        r=scan(self.root)
        a=export(r,self.root,self.output);b=export(r,self.root,self.output)
        self.assertNotEqual(a,b);self.assertTrue(a.exists())
    def test_csv_formula_injection(self):
        for x in ["=1+1","+cmd","-2","@test","  =4","\tvalue"]:
            self.assertTrue(safe_csv(x).startswith("'"))
    def test_cli(self):
        self.put("a",b"a")
        p=subprocess.run([sys.executable,"-m","fit",str(self.root),"--output",str(self.output)],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr);self.assertIn("Report:",p.stdout)
    def test_cli_verify_difference(self):
        self.put("a",b"a");out=export(scan(self.root),self.root,self.output);self.put("a",b"z")
        p=subprocess.run([sys.executable,"-m","fit",str(self.root),"--output",str(self.output),"--baseline",str(out/"manifest.json")],capture_output=True,text=True)
        self.assertEqual(p.returncode,3,p.stderr)
        self.assertTrue(any(self.output.glob("*/verification.json")))

if __name__=="__main__":unittest.main()
