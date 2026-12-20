# Contributing

```bash
pip install -e ".[dev]"
python -m pytest
python tools/independent_check.py
```

Test expectations are hand-calculated from docs/formulas.md, never copied from the tool's output. When a definition changes, update docs/formulas.md and docs/decisions.md in the same change.

These metrics describe a delivery system, not individual people. Contributions that rank or score engineers will not be accepted.
