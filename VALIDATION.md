# Validation — v0.1.1

33 automated unit tests passed on Python 3.12 / Linux using synthetic inputs. Five-file smoke test detected one duplicate group with zero scan errors. Source fixture names, contents and modification times were unchanged. Generated CSV, JSON and XLSX structure were checked; OpenPyXL independently read the workbook. OpenPyXL is not required at runtime.

Windows and actual Microsoft Excel have not yet been independently verified. The GUI smoke test could not run because the test environment had no interactive display. Run RUN_QA_WINDOWS.bat on a test PC to obtain a local receipt. No production data was used.
