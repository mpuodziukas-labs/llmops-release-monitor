PY ?= python3

.PHONY: test mutants regen scrub

# Offline: seeded synthetic traffic, standard library only, no model and no network.
test: scrub
	$(PY) -m unittest discover -s tests

# Break each detector in a scratch copy; the tests must go RED every time. Needs pytest.
mutants:
	$(PY) mutants.py

# Rebuild the generated README blocks from code (seeded, deterministic).
regen:
	$(PY) regen.py

# Tracked code and docs must hold no dotted-quad address.
scrub:
	$(PY) scrub.py

.PHONY: selftest
selftest: mutants  ## planted-bug run: every planted bug must be caught
