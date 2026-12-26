## Summary

## Validation
- [ ] `python3 -m unittest discover -s tests -v` passes
- [ ] If corpus changed: `phase2_harvest.py`, `build_phase2.py`, `promote_release.py`, `build_site.py` re-run and outputs committed
- [ ] If links changed: `link_checker.py` re-run; DEAD links have replacements
- [ ] No secrets or API keys in the diff
