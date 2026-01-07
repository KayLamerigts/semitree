# SemiTree Refactoring Recommendations

Analysis of the SemiTree (V2) codebase against AI-first coding principles.

---

## High Priority

### 1. Data Directory Inconsistency

**Problem**: SemiTree uses inconsistent data directory patterns:
- `datav2/` - V2 data (per CLAUDE.md)
- `data/semitree/sources` - V2 backend default path in `app.py`
- `data/v2/cbg_cache` - V2 CBG cache

**Recommendation**: Standardize on `datav2/` for all V2 data:
- Update `semitree/ui/backend/app.py` line 15: change `data/semitree/sources` → `datav2/sources`
- Update `semitree/core/cbg_client.py`: change `data/v2/cbg_cache` → `datav2/cbg_cache`

**Impact**: Cleaner, predictable data layout aligned with CLAUDE.md documentation.

### 2. Clean Up or Delete Porting Module

**Problem**: `src/porting/` imports from deprecated V1 modules:
```python
from kaytree.graph import source_storage
from porting import compare_legacy as porting_compare_legacy
```

**Files**:
- `src/porting/cli.py`
- `src/porting/gedcom.py`
- `src/porting/init_json.py`
- `src/porting/compare_legacy.py`

**Recommendation**:
- If porting tools are still needed for data migration, update to use `semitree.core` modules
- If migration is complete, delete `src/porting/` entirely (~400 lines)

---

## Medium Priority

### 3. Consider Visualization Features for V2

**Context**: The deprecated V1 had visualization capabilities (fan charts, heatmaps, life paths, GEDCOM export) that don't exist in V2.

**Recommendation**: If these features are wanted in SemiTree:
- Create `semitree/visualization/` module
- Port relevant visualizations from V1 before deletion

**No action needed** if visualizations are not required for V2.

---

## Low Priority / No Changes Needed

### 4. Frontend Organization ✓

The React frontend at `src/semitree/ui/frontend/` is minimal and well-organized:
- `App.tsx`, `main.tsx`
- `components/` - CouplesTable, CoupleDetail, LoadingSpinner
- `hooks/` - useCouples, useJob

**Status**: Follows conventions. No changes needed.

### 5. Backend Structure ✓

The FastAPI backend at `src/semitree/ui/backend/` has good separation:
- `app.py` - App setup and middleware
- `services.py` - Business logic bridge
- `schemas.py` - Pydantic models
- `routes/` - API route handlers (couples, sources, jobs)

**Status**: Clean architecture. No changes needed.

### 6. Core Module Design ✓

`src/semitree/core/` modules are well-structured:
- `models.py` - Clear dataclasses with explicit types
- `graph.py` - Graph operations
- `storage.py` - Source persistence
- `oa_client.py` / `oa_parsing.py` - OpenArchieven API
- `cbg_client.py` - CBG name variants
- `candidate_search.py` - Search logic
- `year_inference.py` - Clean, explicit year range inference
- `name_matching.py` - Fuzzy matching

**Status**: Aligned with AI-first principles (explicit, flat, minimal coupling). No changes needed.

### 7. Test Organization ✓

Tests are colocated as `*_test.py` next to source files per CLAUDE.md guidance.

**Status**: No changes needed.

---

## Summary

| Item | Priority | Action |
|------|----------|--------|
| Data directory paths | High | Standardize on `datav2/` |
| Porting module | High | Update to V2 imports or delete |
| Visualizations | Medium | Port to V2 if wanted |
| Frontend | None | Keep as-is ✓ |
| Backend | None | Keep as-is ✓ |
| Core modules | None | Keep as-is ✓ |
| Tests | None | Keep as-is ✓ |

---

## Conclusion

SemiTree's core architecture is already well-aligned with AI-first principles:
- **Explicit over clever** - Code is straightforward and readable
- **Flat structure** - Minimal nesting, clear module boundaries
- **Minimal coupling** - Files can be regenerated independently
- **Predictable layout** - Consistent patterns throughout

The main improvements are:
1. Standardizing data paths to match CLAUDE.md documentation
2. Cleaning up the porting module dependency on deprecated V1 code
