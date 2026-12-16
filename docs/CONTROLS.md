# Controls

This is a control template, not an operating control. Each row names a NIST control this repo supports and the command that shows it. "Supports" means the repo is evidence toward the control. It does not mean that any system has put the control in place or that the control works there.

<!-- controls:begin sha=95bffbf0 -->
| framework | control | control title | what this repo does | proving command |
|---|---|---|---|---|
| NIST AI RMF 1.0 | MANAGE 4.1 | Risk treatments, response, recovery and communication documented and monitored | Catches seven planted release failures and passes four clean controls, covering canary rollback and drift alerts. | `python3 evaluate.py` |
| NIST SP 800-53 Rev 5 | AU-10 | Non-repudiation | Breaks the hash chain on an edited or deleted audit entry and runs the offline test suite. | `make test` |
| NIST SP 800-53 Rev 5 | SA-11(7) | Verify Scope of Testing and Evaluation | Breaks each detector in a scratch copy and requires the tests to catch it. | `make mutants` |
| NIST SP 800-53 Rev 5 | SI-7 | Software, Firmware, and Information Integrity | Regenerates README output, canary table and evidence table from code instead of hand edits. | `make regen` |
| NIST SP 800-53 Rev 5 | CM-6 | Configuration Settings | Checks that no IP literal appears in a tracked file. | `make scrub` |
<!-- controls:end -->

The OSCAL file [controls/assessment-results.json](controls/assessment-results.json) also holds the 5 SP 800-53 and AI RMF rows. The receipts-to-oscal tool wrote it in OSCAL 1.1.x from one run of each command. It leaves out the CSF 2.0, SSDF and AI 600-1 rows, because the tool reads only SP 800-53 and AI RMF ids. A script writes this page. To change it, edit the row source and rebuild.
