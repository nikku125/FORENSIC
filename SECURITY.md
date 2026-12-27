# Security Policy — FORENSIC

## Supported Versions
| Version | Supported |
| ------- | --------- |
| 1.0.x   | Yes       |

## Reporting a Vulnerability
If you discover a security vulnerability in **FORENSIC**, please do **not** open a public issue containing exploit details or sensitive evidence data.

Provide:
- Application version (`v1.0.0`) and Windows version
- Affected page or module
- Steps to reproduce using **synthetic test data only** (never send personal forensic images or recovered files)
- Expected vs. actual behavior

## Security Design Principles
- **Offline-first & zero telemetry**: No forensic images, recovered files, filenames, or case data are uploaded to any server.
- **Read-only evidence policy**: Physical drives and forensic images are opened read-only and never modified.
- **Safe local storage**: Writable user data lives in `%LOCALAPPDATA%\FORENSIC`, separated from `C:\Program Files\FORENSIC`.
- **Untrusted input handling**: All recovered files and forensic images are treated as untrusted and never executed automatically.
