# File Integrity Toolkit (FIT) — v0.1.1

**Independent offline utility • Windows/Linux • Python 3.10+ • No API key • No runtime third-party packages**

File Integrity Toolkit is an independent offline utility for checking file integrity and identifying duplicate candidates without modifying source files. Released under the MIT License.

## Quick start (Windows)

1. Install Python 3.10 or newer from the official https://www.python.org/downloads/windows/ if not installed (free; include Tcl/Tk and the Python launcher). No pip install is needed.
2. Extract this ZIP into a new dedicated folder; never extract into a production model or a folder to be scanned.
3. Double-click `START_WINDOWS.bat` or open Command Prompt here and run `py -3 -m fit`.
4. Select a folder to inspect, optionally select a prior complete manifest for comparison, then click **Read-only scan** / **Quét chỉ đọc**.
5. View duplicates, all files, or errors. Click **Export reports** / **Xuất báo cáo** and select an existing output directory outside the scanned folder. A new unique subdirectory will be created; no previous report is overwritten.
6. Set language to vi or en with the top-right menu.

### CLI (Windows or Linux)

    python -m fit "path/to/input" --output "path/to/output"
    python -m fit "path/to/input" --output "path/to/output" --baseline "path/to/manifest.json"
    python -m unittest discover -s tests -v

Use `py -3` instead of `python` on Windows if the launcher is installed. Output parent must exist and be outside the input tree. CLI exit codes: 0 successful complete scan (and no differences if verifying); 1 invalid request or error; 2 incomplete scan; 3 verified differences. If verification is inconclusive the CLI refuses comparison; perform a regular scan to export partial results.

## Features

- Read ordinary files in 1 MiB chunks; calculate SHA-256, size and relative path.
- Group only files with equal size and SHA-256. These are duplicate candidates; there is no deletion, deduplication or file move.
- Detect typical concurrent changes via identity, size, modification/change timestamps before/after hashing. Skip symlinks, Windows reparse points and nonregular entries.
- Record inaccessible entries and cancellation; incomplete scans are not accepted for baseline verification.
- Report: manifest.json (raw relative paths, hashes, summary, groups), inventory.csv (Excel-friendly UTF-8 BOM), duplicates.csv, inventory.xlsx (real XLSX, no formula cells), verification.json when a comparison is conclusive.
- No network communication, telemetry, server, cloud sync, or runtime paid services. Reports are written only into a new folder selected by the user.
- GUI is bilingual, uses a background worker and offers cancellation during scan; preview capped at 2,000 rows, exported reports not capped at that preview limit. XLSX splits sheets at the Excel row limit.

## Safety and limitations

This is an inventory tool, not a secure sandbox, forensic write blocker, backup tool, or guarantee of identical physical storage. Reading may update access-time metadata, trigger cloud-placeholder hydration or filesystem/antivirus activity. Use a stable local test directory, do not scan actively changing directories or untrusted hostile directory trees. File-change checks are best-effort, not a snapshot; Windows filesystem races and special devices are not comprehensively tested. Identical SHA-256 + size is strong evidence but not a byte-for-byte verification. Hardlinks and compressed/sparse files make logical redundant-byte totals unsuitable as a reclaimable-storage estimate. Empty files are included. Reports include relative filenames and hashes; review before sharing. Baselines are unsigned; authenticity must be established independently. CSV formula-looking cells are prefixed with apostrophes; JSON retains exact paths. Very long Excel strings may be truncated by cell limits; JSON is authoritative. Formula-like values remain text in XLSX. Runtime memory grows with number of entries; no large-million-file benchmark yet. Unusually encoded POSIX filenames are escaped in CSV and replaced in XLSX where XML forbids them; JSON preserves escaped original values. Partial report generation on disk full/permission error may leave files in the freshly created report directory. Check the parseable EXPORT_COMPLETE.json written last; its scan_complete field separately indicates whether the scan was complete.

Validation was performed on a Linux/Python 3.12 environment with synthetic data. Windows operation, Tk visual rendering, and actual Microsoft Excel are not yet verified. Tkinter import and compilation passed; XLSX was parsed with OpenPyXL as an independent test tool only (not a runtime dependency).

## Tiếng Việt

**Mục đích:** Kiểm kê và xác minh dữ liệu tại máy, phát hiện nhóm file giống nhau bằng SHA-256. Không tự động xóa, di chuyển, đổi tên hoặc ghi đè file nguồn.

**Cách sử dụng:** Giải nén ra thư mục riêng, cài Python miễn phí nếu cần, chạy START_WINDOWS.bat. Chọn thư mục thử nghiệm, bấm Quét chỉ đọc. Lọc Tất cả / Trùng lặp / Lỗi - bỏ qua. Chọn Xuất báo cáo và lưu bên ngoài thư mục đang quét. Có thể chọn manifest.json của lần quét đầy đủ trước để kiểm tra tệp mới, thiếu, thay đổi hoặc không đổi.

Lưu ý: Kết quả trùng lặp là ứng viên kiểm tra thủ công; dung lượng trùng logic không phải dung lượng có thể giải phóng. Nếu thấy lỗi/bỏ qua/dừng giữa chừng, kết quả không đầy đủ. Không quét thư mục đồng bộ đang tải dữ liệu hoặc model sản xuất đang chỉnh sửa. Đọc file có thể làm thay đổi thời điểm truy cập. Báo cáo chứa tên tương đối và hash; không gửi ra ngoài khi chưa duyệt.

**Kiểm thử trên Windows:** chạy RUN_TESTS_WINDOWS.bat; thử GUI với dữ liệu tự tạo (ví dụ hai file văn bản có nội dung giống nhau, một file khác), kiểm tra báo cáo và bảo đảm các file gốc vẫn nguyên vẹn. Không cần thông tin đăng nhập, API hay dịch vụ trả phí.

**Giấy phép:** MIT. Xem LICENSE. Đây là bản phát hành sớm; chưa có số liệu sử dụng cộng đồng đã xác minh. Hoan nghênh báo cáo lỗi và đề xuất cải tiến.

## One-click QA (Windows)

Double-click RUN_QA_WINDOWS.bat from a fully extracted project folder. It runs automated tests and a five-file synthetic scan using a temporary directory, validates CSV/JSON/XLSX structure and source contents/mtime, and attempts a live Tk component smoke test (construction, scan, filters, language and export). The test UI is withdrawn; this is not a visual review. It does not scan your drives or connect to GitHub. A new FIT-QA-RESULT-* folder contains QA_REPORT.json and QA_TEST_LOG.txt. Report status PASS means automated checks and Tk smoke passed; PASS_CORE_GUI_PENDING means core passed but GUI was unavailable; FAIL requires repair. Some OS-specific tests may be skipped on Windows (symlink privilege, POSIX filenames). Review the log before sharing. No installer or network access is invoked. Actual Excel application compatibility and GUI visual layout must still be checked on Windows.

**Windows:** Chạy RUN_QA_WINDOWS.bat một lần. Khi xong, gửi lại QA_REPORT.json trong thư mục FIT-QA-RESULT-* mới. Không cần cung cấp tên máy, mật khẩu, token hoặc dữ liệu công ty. Nếu thiếu Python, công cụ dừng thay vì tự cài đặt.
