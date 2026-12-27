# FORENSIC v1.0.0 — Final Security Audit Report

**Audit Date:** 2026-12-27  
**Application Version:** 1.0.0 (Windows x64)  
**Installer:** `D:\New folder\forensic\release\FORENSIC_Setup_v1.0.0_x64.exe`  
**Installer Size:** `62,212,975` bytes (`59.33 MiB`)  
**Installer SHA-256:** `cbc01ac9148589d5b2efdd94ae68b3800062855e1bbf14ff20cd9de77157cba9`  
**Code-Signing Status:** Unsigned (no Authenticode certificate configured)

## Security Tool Results
1. **Bandit 1.9.4** (8,161 lines of code):
   - Initial scan flagged 2 B324 findings (`md5`/`sha1` in `backend/hash_verifier.py`).
   - Fixed by marking both `usedforsecurity=False` (SHA-256 remains the primary security hash; MD5/SHA-1 are retained only for legacy forensic dual-hashing compatibility).
   - Re-scan result: **`No issues identified.` (0 High, 0 Medium)**.
2. **pip-audit 2.10.1** (`requirements.txt`):
   - Found **1 known vulnerability**: `pillow 13.0.0` — `CVE-2026-137940` (no upstream fix version listed yet).
3. **Microsoft Defender (`MpCmdRun.exe`)**:
   - `Scanning D:\New folder\forensic\release\FORENSIC_Setup_v1.0.0_x64.exe found no threats.`
4. **Unit & Security Regression Tests**:
   - `python -m unittest discover -s tests -p "test_*.py"` — **50 / 50 tests passed in 0.318s**.

## Vulnerabilities Found & Fixed
- **Medium — CSV Formula Injection** (`backend/recovery_report.py`, `backend/report_generator.py`): Fixed with `_csv_safe()`.
- **Medium — Missing Subprocess Timeouts** (`backend/video_validator.py`): Fixed with `timeout=60` (`ffprobe`) and `timeout=600` (`ffmpeg`).
- **Bandit B324 (`md5`/`sha1`)** (`backend/hash_verifier.py`): Marked `usedforsecurity=False`.

## Pillow CVE-2026-137940 (`GHSA-rr9w-vmjp-9cg9`) Assessment
- **Status:** **Not Affected (Low Residual Risk)**
- **Root Cause:** Integer overflow / `SIGFPE` crash (CWE-190) in **`PIL.ImageMath`** (`DIV_I` / `MOD_I`) when evaluating `INT32_MIN / -1` or `INT32_MIN % -1` on crafted mode-`I` signed 32-bit TIFF images.
- **FORENSIC Exposure:** FORENSIC **never imports or calls `PIL.ImageMath`**. Pillow is used in only one place (`backend/file_validator.py`) for `Image.open(p)` header validation; UI previews and thumbnails use Qt `QPixmap`.
- **Fix Availability:** No upstream fix version is published yet (`fix_versions: []`; latest on PyPI is `13.0.0`, while this dev environment had `Pillow 12.1.1` installed).
- **Action:** Documented; no code or dependency change needed. Re-evaluate when Pillow publishes a patched release.

## Remaining Risks & Pending Manual Checks
- **Installer is unsigned** (Windows SmartScreen warning expected until signed with an Authenticode certificate).
- **Clean Windows 10/11 VM install/uninstall verification** is pending manual testing.

## Final Release Readiness
**Status:** `READY WITH DOCUMENTED LIMITATIONS`
