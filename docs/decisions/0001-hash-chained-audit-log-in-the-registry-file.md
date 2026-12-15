# 0001 Hash-chained audit log in the registry file

## Context

Every promotion and rollback is written to an audit log. A log that can be edited without a trace is no evidence of what a release decided.

## Choice

The audit log lives in the same JSON file as the registry. Each entry stores the hash of the entry before it (`entry_hash` and `verify_chain` in `releasemon.py`). Editing or deleting any entry in the middle breaks the chain from that point. `tests/test_release_monitor.py` (`test_chain_detects_edit_and_delete`) and the planted row `tampered audit entry` in `python3 evaluate.py` check it, and the `untouched audit log` control must stay intact.

## Option turned down

An external log service or signed entries. Either would anchor the newest entries, but it needs infrastructure or key handling, and this repo is standard library only and offline.

## Cost

Nothing outside the file anchors the head, so cutting off the newest entries is not detected. The README says so under Limitations. Anyone who can rewrite the whole file can also recompute every hash.
