# Legacy artefacts

This directory holds **historical scripts and exploration dumps** kept on
disk for local reference only. **It is gitignored — files here are NOT
pushed to the remote.** New code must live under `src/auto_vtable/`.

## Contents

| File | What it was |
|---|---|
| `vtable_tester.py`, `fast_vtable_helper.py`, `vtable_helper_advance.py`, `testVtable.py`, `test_vtable_helper.py` | Original VTable spike scripts. Superseded by `auto_vtable.core.FastVTableHelper`. |
| `set_LoginAuth.py`, `login_keepalive.py` | Original login flow. Superseded by `auto_vtable.auth`. |
| `test_ui*.py` | Ad-hoc UI scripts (multiple "copy" duplicates). |
| `explore_*.py`, `gen_testcases_material_application.py` | One-off exploration / test-case generation tools. |
| `*.md` | Hand-written notes that informed the current design. |
| `*.json`, `*.png`, `*.xlsx` | Data dumps and screenshots from those scripts. |

## Policy

- **Excluded from lint, type-checking and pytest.** Don't fix style issues here.
- **Do not import from `legacy/` in new code.** If something is still useful,
  port it into the appropriate sub-package (`core/`, `pages/`, `auth/`, …).
- Safe to delete once nothing here is referenced elsewhere.
