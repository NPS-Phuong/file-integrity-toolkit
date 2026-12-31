"""Tk desktop interface. No network access or data deletion operations."""
from __future__ import annotations
import json
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from .core import scan, compare
from .report import export

TEXT = {
    "vi": {"subtitle":"Kiểm kê tệp • SHA-256 • Phát hiện trùng lặp", "root":"Thư mục cần quét", "browse":"Chọn…",
           "baseline":"Manifest đối chiếu (không bắt buộc)", "clear":"Bỏ chọn", "start":"Quét chỉ đọc", "cancel":"Dừng quét",
           "export":"Xuất báo cáo", "ready":"Sẵn sàng. Không sửa/xóa tệp nguồn.", "scanning":"Đang quét",
           "done":"Đã quét", "partial":"Kết quả chưa đầy đủ", "ok":"Tệp đã băm", "errors":"Lỗi", "skipped":"Bỏ qua",
           "groups":"Nhóm trùng", "bytes":"Dung lượng đã băm", "redundant":"Byte trùng logic (không phải dung lượng thu hồi)",
           "all":"Tất cả", "dups":"Trùng lặp", "issues":"Lỗi / bỏ qua", "path":"Đường dẫn tương đối", "size":"Byte",
           "status":"Trạng thái", "hash":"SHA-256", "detail":"Chi tiết / nhóm", "preview":"Xem trước tối đa 2.000 dòng; báo cáo chứa toàn bộ dữ liệu.",
           "dest":"Chọn thư mục lưu bên ngoài thư mục quét", "exporting":"Đang xuất báo cáo…", "saved":"Đã lưu",
           "verify":"Đối chiếu", "inconclusive":"Không thể kết luận đối chiếu", "close":"Hãy dừng và đợi tác vụ hoàn tất rồi đóng ứng dụng.",
           "badroot":"Hãy chọn thư mục tồn tại.", "empty":"Chưa có kết quả.", "privacy":"Báo cáo chứa tên tệp tương đối; chỉ chia sẻ sau khi kiểm tra.",
           "changed":"Thay đổi", "missing":"Thiếu", "new":"Mới", "unchanged":"Không đổi", "baseline_fail":"Không thể đọc manifest.", "entry_ok":"Đạt", "entry_error":"Lỗi", "entry_skipped":"Bỏ qua"},
    "en": {"subtitle":"File inventory • SHA-256 • Duplicate detection", "root":"Folder to scan", "browse":"Browse…",
           "baseline":"Baseline manifest (optional)", "clear":"Clear", "start":"Read-only scan", "cancel":"Cancel scan",
           "export":"Export reports", "ready":"Ready. Source files are never modified or deleted.", "scanning":"Scanning",
           "done":"Scan finished", "partial":"Incomplete result", "ok":"Hashed files", "errors":"Errors", "skipped":"Skipped",
           "groups":"Duplicate groups", "bytes":"Hashed bytes", "redundant":"Logical duplicate bytes (not reclaimable storage)",
           "all":"All files", "dups":"Duplicates", "issues":"Errors / skipped", "path":"Relative path", "size":"Bytes",
           "status":"Status", "hash":"SHA-256", "detail":"Details / group", "preview":"Preview limited to 2,000 rows; reports contain all entries.",
           "dest":"Select report destination outside the scan folder", "exporting":"Exporting reports…", "saved":"Saved",
           "verify":"Verification", "inconclusive":"Verification inconclusive", "close":"Cancel and wait for the operation to finish before closing.",
           "badroot":"Select an existing folder.", "empty":"No results yet.", "privacy":"Reports contain relative filenames; review before sharing.",
           "changed":"Changed", "missing":"Missing", "new":"New", "unchanged":"Unchanged", "baseline_fail":"Cannot read manifest.", "entry_ok":"OK", "entry_error":"Error", "entry_skipped":"Skipped"}
}

class App:
    def __init__(self, root):
        self.win=root
        root.title("File Integrity Toolkit 0.1.1")
        root.geometry("1120x730"); root.minsize(760,560)
        self.lang=tk.StringVar(value="vi")
        self.folder=tk.StringVar(); self.baseline=tk.StringVar()
        self.status=tk.StringVar(); self.summary=tk.StringVar(); self.verif=tk.StringVar()
        self.messages=queue.Queue(); self.cancel=threading.Event()
        self.report=None; self.verification=None; self.verify_error=None
        self.scanned_root=None; self.busy=None; self.filter="all"
        root.configure(bg="#f1f5f9")
        style=ttk.Style(root); style.theme_use("clam")
        style.configure("TFrame",background="#f1f5f9")
        style.configure("TLabel",background="#f1f5f9",foreground="#172b42",font=("Segoe UI",10))
        style.configure("Title.TLabel",font=("Segoe UI",22,"bold"),foreground="#123047")
        style.configure("Accent.TButton",background="#12675d",foreground="white",font=("Segoe UI",10,"bold"),padding=9)
        style.map("Accent.TButton",background=[("disabled","#91aaa7"),("active","#0d514a")])
        style.configure("TButton",padding=6,font=("Segoe UI",10))
        style.configure("Treeview",rowheight=27,font=("Segoe UI",10),background="#ffffff",fieldbackground="#ffffff")
        style.configure("Treeview.Heading",font=("Segoe UI",10,"bold"),background="#dce7ee",foreground="#123047")
        body=ttk.Frame(root,padding=18); body.pack(fill="both",expand=True)
        top=ttk.Frame(body);top.pack(fill="x")
        ttk.Label(top,text="File Integrity Toolkit",style="Title.TLabel").pack(side="left")
        language=ttk.Combobox(top,textvariable=self.lang,values=["vi","en"],state="readonly",width=6);language.pack(side="right")
        language.bind("<<ComboboxSelected>>",lambda e:self.translate())
        self.sub=ttk.Label(body);self.sub.pack(anchor="w",pady=(0,15))
        fields=ttk.Frame(body);fields.pack(fill="x");fields.columnconfigure(1,weight=1)
        self.root_label=ttk.Label(fields);self.root_label.grid(row=0,column=0,sticky="w",padx=(0,10))
        self.root_entry=ttk.Entry(fields,textvariable=self.folder);self.root_entry.grid(row=0,column=1,sticky="ew",pady=4)
        self.browse=ttk.Button(fields,command=lambda:self.choose(self.folder,False));self.browse.grid(row=0,column=2,padx=5)
        self.base_label=ttk.Label(fields);self.base_label.grid(row=1,column=0,sticky="w",padx=(0,10))
        self.base_entry=ttk.Entry(fields,textvariable=self.baseline);self.base_entry.grid(row=1,column=1,sticky="ew",pady=4)
        self.base_browse=ttk.Button(fields,command=lambda:self.choose(self.baseline,True));self.base_browse.grid(row=1,column=2,padx=5)
        self.clear=ttk.Button(fields,command=lambda:self.baseline.set(""));self.clear.grid(row=1,column=3)
        controls=ttk.Frame(body);controls.pack(fill="x",pady=(10,8))
        self.start=ttk.Button(controls,style="Accent.TButton",command=self.start_scan); self.start.pack(side="left")
        self.stop=ttk.Button(controls,command=self.cancel.set);self.stop.pack(side="left",padx=8)
        self.save=ttk.Button(controls,command=self.start_export); self.save.pack(side="left")
        self.progress=ttk.Progressbar(controls,mode="indeterminate",length=160);self.progress.pack(side="right",padx=4)
        ttk.Label(body,textvariable=self.status,wraplength=1000).pack(anchor="w",pady=3)
        ttk.Label(body,textvariable=self.summary,font=("Segoe UI",11,"bold"),wraplength=1000).pack(anchor="w",pady=3)
        ttk.Label(body,textvariable=self.verif,wraplength=1000).pack(anchor="w",pady=3)
        filterbar=ttk.Frame(body);filterbar.pack(fill="x",pady=6)
        self.filters={}
        for key in ("all","dups","issues"):
            button=ttk.Button(filterbar,command=lambda k=key:self.set_filter(k))
            button.pack(side="left",padx=(0,6));self.filters[key]=button
        frame=ttk.Frame(body);frame.pack(fill="both",expand=True)
        self.table=ttk.Treeview(frame,columns=("path","size","status","hash","detail"),show="headings",selectmode="browse")
        for key,w in zip(("path","size","status","hash","detail"),(340,95,85,220,180)):
            self.table.column(key,width=w,stretch=key=="path",anchor="e" if key=="size" else "w")
        self.table.tag_configure("error",foreground="#a53c36");self.table.tag_configure("duplicate",foreground="#12675d")
        y=ttk.Scrollbar(frame,orient="vertical",command=self.table.yview)
        x=ttk.Scrollbar(frame,orient="horizontal",command=self.table.xview)
        self.table.configure(yscrollcommand=y.set,xscrollcommand=x.set)
        frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
        self.table.grid(row=0,column=0,sticky="nsew");y.grid(row=0,column=1,sticky="ns");x.grid(row=1,column=0,sticky="ew")
        self.preview=ttk.Label(body);self.preview.pack(anchor="w",pady=(6,0))
        self.privacy=ttk.Label(body,wraplength=980);self.privacy.pack(anchor="w",pady=3)
        self.status_key="ready";self.status_arg=""
        self.translate(); self.update_controls()
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.after(70,self.poll)
    def t(self,key):return TEXT[self.lang.get()][key]
    def show_status(self,key,arg=""):
        self.status_key=key;self.status_arg=str(arg);self.status.set(self.t(key)+(" — "+str(arg) if arg else ""))
    def translate(self):
        for widget,key in ((self.sub,"subtitle"),(self.root_label,"root"),(self.base_label,"baseline"),
                           (self.browse,"browse"),(self.base_browse,"browse"),(self.clear,"clear"),(self.start,"start"),
                           (self.stop,"cancel"),(self.save,"export"),(self.preview,"preview"),(self.privacy,"privacy")):
            widget.configure(text=self.t(key))
        for k,b in self.filters.items(): b.configure(text=self.t(k))
        for k in ("path","size","status","hash","detail"): self.table.heading(k,text=self.t(k))
        self.show_status(self.status_key,self.status_arg);self.refresh_summary();self.set_filter(self.filter)
    def choose(self,var,file):
        selected=(filedialog.askopenfilename(filetypes=[("JSON manifest","*.json")]) if file else filedialog.askdirectory())
        if selected:var.set(selected)
    def update_controls(self):
        for widget in (self.start,self.browse,self.base_browse,self.root_entry,self.base_entry,self.clear):
            widget.configure(state="disabled" if self.busy else "normal")
        self.stop.configure(state="normal" if self.busy=="scan" else "disabled")
        self.save.configure(state="normal" if self.report and not self.busy else "disabled")
    def start_scan(self):
        folder=self.folder.get().strip()
        if not folder or not Path(folder).is_dir():
            messagebox.showerror("File Integrity Toolkit",self.t("badroot"));return
        self.report=None;self.verification=None;self.verify_error=None;self.scanned_root=str(Path(folder).absolute())
        baseline=self.baseline.get().strip();self.cancel.clear();self.busy="scan"
        self.set_filter("all");self.refresh_summary();self.update_controls();self.progress.start(12);self.show_status("scanning")
        def worker():
            last=0.0
            def progress(n,p):
                nonlocal last
                now=time.monotonic()
                if now-last>=0.12:
                    self.messages.put(("progress",(n,p)));last=now
            try:
                report=scan(self.scanned_root,self.cancel,progress)
                verification=None; error=None
                if baseline:
                    try:
                        with Path(baseline).open(encoding="utf-8") as f: verification=compare(json.load(f),report)
                    except (OSError,ValueError,KeyError,TypeError) as exc: error=type(exc).__name__
                self.messages.put(("result",(report,verification,error)))
            except Exception as exc: self.messages.put(("error",str(exc)))
        threading.Thread(target=worker,daemon=True).start()
    def start_export(self):
        target=filedialog.askdirectory(title=self.t("dest"))
        if not target:return
        self.busy="export";self.update_controls();self.progress.start(12);self.show_status("exporting")
        def worker():
            try:self.messages.put(("saved",str(export(self.report,self.scanned_root,target,self.verification))))
            except Exception as exc:self.messages.put(("error",str(exc)))
        threading.Thread(target=worker,daemon=True).start()
    def refresh_summary(self):
        if not self.report:self.summary.set("");self.verif.set("");return
        r=self.report;c=r["counts"];g=r["duplicate_groups"]
        self.summary.set(f'{self.t("ok")}: {c["ok"]:,}    |    {self.t("errors")}: {c["error"]:,}    |    {self.t("skipped")}: {c["skipped"]:,}    |    {self.t("groups")}: {len(g):,}    |    {self.t("bytes")}: {r["total_hashed_bytes"]:,}\n{self.t("redundant")}: {sum(i["logical_redundant_bytes"] for i in g):,}')
        if self.verification is not None:
            self.verif.set(self.t("verify")+": "+" | ".join(f'{self.t(k)}: {len(self.verification[k])}' for k in ("unchanged","changed","missing","new")))
        else:self.verif.set(self.t("inconclusive") if self.verify_error else "")
    def set_filter(self,key):
        self.filter=key;self.table.delete(*self.table.get_children())
        if not self.report:return
        membership={p:i for i,g in enumerate(self.report["duplicate_groups"],1) for p in g["paths"]}
        count=0
        for e in self.report["entries"]:
            p=e["path"]; group=membership.get(p)
            if (key=="dups" and group is None) or (key=="issues" and e["status"]=="ok"):continue
            self.table.insert("","end",values=(p,e["size"] if e["size"] is not None else "",self.t("entry_"+e["status"]),e["sha256"] or "",f"#{group}" if group else e["detail"]),tags=("error" if e["status"]!="ok" else "duplicate" if group else "",))
            count+=1
            if count>=2000:break
    def poll(self):
        try:
            while True:
                kind,value=self.messages.get_nowait()
                if kind=="progress":self.show_status("scanning",f"{value[0]:,} — {value[1]}")
                elif kind=="result":
                    self.report,self.verification,self.verify_error=value
                    self.busy=None;self.progress.stop();self.update_controls()
                    self.show_status("done" if self.report["complete"] else "partial")
                    self.refresh_summary();self.set_filter(self.filter)
                elif kind=="saved":
                    self.busy=None;self.progress.stop();self.update_controls();self.show_status("saved",value)
                    messagebox.showinfo("File Integrity Toolkit",self.t("saved")+": "+value)
                elif kind=="error":
                    self.busy=None;self.progress.stop();self.update_controls();self.show_status("ready")
                    messagebox.showerror("File Integrity Toolkit",value)
        except queue.Empty:pass
        self.win.after(70,self.poll)
    def close(self):
        if self.busy:
            if self.busy=="scan":self.cancel.set()
            messagebox.showinfo("File Integrity Toolkit",self.t("close"))
        else:self.win.destroy()

def launch():
    root=tk.Tk();App(root);root.mainloop()
