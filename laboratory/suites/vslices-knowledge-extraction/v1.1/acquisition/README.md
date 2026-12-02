# Spanish natural-source acquisition

Run from repository root using PowerShell 7 and Python 3.9+ (standard library only):

```powershell
.\acquire-sources.ps1 -Plan
.\acquire-sources.ps1
# Or one domain:
.\acquire-sources.ps1 -Domain resource-booking -MaxDocuments 3
```

Upload the resulting results/acquisition/natural-sources-*.zip to the research conversation. No credentials, inference, training or Git changes are needed. Raw bytes, SHA-256, URLs, retrieval timestamps, HTTP metadata, institutional attribution, catalog and per-request errors are packaged. HTML has a separate derived text view; PDFs and office documents remain raw. Publication date and rights remain unknown unless independently established. Sources are candidates, not guaranteed accessible or semantically suitable. The 28 seed URLs come from earlier catalogues and BCN XML endpoints; exact live response not verified in this environment.

Only same-host direct document links from seed HTML are followed (max 3 default); no broad crawling, login, dynamic browser execution, bypass of access restrictions or external redirects. Large files are skipped; failure of one source does not abort other sources. Never treat HTML login/error pages as valid documents merely because HTTP succeeds. Review ZIP for personal information before sharing; no patient-level or customer-level records are requested. Do not commit raw ZIPs or use acquired material for training. Licenses and privacy must be reviewed before extracting evaluation records; source families must be tracked across discovery/evaluation. Natural passages preserve exact text; derived text is explicitly distinguished. Links outside the allowed host and JS-driven indexes may require manual downloads after review. This tool does not guarantee 48 usable records/domain or independently annotated gold. It does not change V1 or V1.1.1 counts.
