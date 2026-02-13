Code Critic Audit Report — document-splitting-service

PROJECT_TYPE: web API + batch processor daemon
LANGUAGE:     Python 3.11+
FRAMEWORK:    FastAPI + asyncio
DEPLOYMENT:   Docker Compose (self-hosted)
AUDIENCE:     internal (B2B document processing)
SENSITIVITY:  handles scanned documents (likely PII)
TEAM_SIZE:    small team
MATURITY:     MVP / early production
Findings
[SEVERITY: HIGH] — Security > Missing Authentication
File: app.py:117-122
What: No authentication on any API endpoint. CORS is allow_origins=["*"] with a TODO comment "Configure for production".
Why it matters: Any network-reachable client can invoke /api/v1/split and /api/v1/split-by-registers, uploading arbitrary files and triggering processing. Combined with allow_credentials=True, this is a credential-leak vector if cookies exist.
Blast radius: System-wide — all endpoints unprotected.
Fix: Add API key middleware or mTLS. At minimum, restrict CORS to known origins. If internal-only, bind to 127.0.0.1 or use a reverse proxy with auth.
[SEVERITY: HIGH] — Security > Path Traversal in LocalFilesystem
File: local.py:37-50
What: _resolve_path() accepts absolute paths and returns them directly without checking they're within base_path. The API has validation (_validate_local_input_path), but the batch processor calls LocalFilesystem directly with user-derived paths from .env — no containment check.
Why it matters: If LOCAL_INPUT_DIR or LOCAL_OUTPUT_DIR env vars are misconfigured or injected, the processor could read/write arbitrary paths.
Blast radius: Batch processor path — any filesystem operation.
Fix: Add containment check in _resolve_path:
BEFORE:


def _resolve_path(self, path: str) -> Path:
    p = Path(path)
    if p.is_absolute():
        return p
    return (self._base_path / p).resolve()
AFTER:


def _resolve_path(self, path: str) -> Path:
    p = Path(path)
    if p.is_absolute():
        resolved = p.resolve()
    else:
        resolved = (self._base_path / p).resolve()
    if self._base_path and not str(resolved).startswith(str(self._base_path)):
        raise ValueError(f"Path escapes base directory: {path}")
    return resolved
[SEVERITY: HIGH] — Performance > CPU Contention from Parallel Batches
File: batch_processor.py:80
What: max_parallel_batches = 3 is hardcoded. With 3 batches × 10 pages/chunk × 3 strategies = 90 CPU-bound tasks on 16 threads, chunks go from 9s (1 batch) to 3.5 minutes (2+ batches).
Why it matters: Observed in production — 23x slowdown from CPU oversubscription. Running batches sequentially would be faster.
Blast radius: All batch processing performance.
Fix: Make configurable via .env (e.g., BATCH_MAX_PARALLEL=1). Default to 1 for CPU-bound workloads.
[SEVERITY: HIGH] — Testing Gaps > Definitive Override Logic Untested
File: test_register_detection.py
What: _check_definitive_overrides() — the Trennblatt keyword override and edge_holes+OCR combined override — has zero direct test coverage. This is the highest-impact code path in register detection.
Why it matters: A regression here would cause either massive false positives (as seen with the 151/222 incident) or missed registers with no test catching it.
Blast radius: Register detection correctness.
Fix: Add tests for: (1) Trennblatt keyword → 0.99 confidence, (2) >4 holes + OCR sparse → 0.95, (3) >4 holes + OCR not sparse → falls through, (4) ≤4 holes → falls through.
[SEVERITY: MEDIUM] — Dead Code > Unused Dependency
File: pyproject.toml
What: dependency-injector = "^4.48.3" is declared but never imported anywhere. The codebase uses FastAPI's Depends() pattern.
Why it matters: Increases Docker image size and attack surface with an unused C-extension package.
Blast radius: Build time, image size.
Fix: Remove from [tool.poetry.dependencies].
[SEVERITY: MEDIUM] — Dead Code > 5 Dead Functions in image_utils.py
File: image_utils.py
What: The following functions are never called anywhere:
validate_register_by_dimensions() (line 284)
load_tiff_as_pil_image() (line 111)
create_page_iterator() (line 341)
extract_page_number() (line 316)
get_tiff_page_pairs() (only used in archived/)
Why it matters: ~140 lines of unmaintained code creating confusion about which detection path is canonical.
Blast radius: Developer confusion, especially validate_register_by_dimensions which uses different threshold (1.3) than the actual DimensionRegisterStrategy (1.5).
Fix: Delete dead functions. They're in git history if ever needed.
[SEVERITY: MEDIUM] — Dead Code > Unused Method detect_without_prefilter()
File: ocr_sparsity_register.py
What: detect_without_prefilter() method is defined but never called from anywhere in the codebase. The _skip_prefilter flag it sets is also effectively dead.
Why it matters: Misleading — suggests there's a code path that bypasses the pre-filter when there isn't.
Blast radius: This file only.
Fix: Remove the method and _skip_prefilter flag.
[SEVERITY: MEDIUM] — Code Smell > Stale Comment in dependencies.py
File: dependencies.py:326
What: Comment says # With dimension(0.3) + edge_holes(0.5), both must agree for confidence > 0.5 but actual weights are dimension=2.0, edge_holes=0.5, ocr_sparsity=2.0.
Why it matters: A developer reading this comment would have a completely wrong mental model of how the weighted combination works.
Blast radius: Developer understanding.
Fix: Update comment to reflect actual weights.
[SEVERITY: MEDIUM] — Code Smell > NoOp Provider Defined in 2 Places
File: batch_processor.py:169-187 and dependencies.py:75-91
What: Two separate _NoOpProvider / NoOpProvider classes with identical logic. Also separate _NoOpBoundaryStrategy and _NoOpRegisterStrategy in dependencies.py.
Why it matters: DRY violation. If the provider protocol changes, both must be updated.
Blast radius: Cross-module.
Fix: Extract a single NoOpProvider to providers/noop.py and import in both places.
[SEVERITY: MEDIUM] — Performance > Redundant TIFF Decode (3x per page)
File: dimension_register.py:103, edge_holes_register.py:127, ocr_sparsity_register.py
What: Each strategy independently calls Image.open(BytesIO(image)) to decode TIFF bytes. For a 300-page batch, that's 900 TIFF decodes instead of 300.
Why it matters: TIFF decoding is not free — it's memory-intensive and involves decompression. Triples memory allocation and CPU time for image handling.
Blast radius: All register detection.
Fix: Decode once in RegisterDetectionAgent.detect_register() and pass the decoded PIL Image/numpy array to strategies.
[SEVERITY: MEDIUM] — Architecture > models/ Package is Legacy but Still Exists
File: models/
What: Marked as legacy ("use core/types.py instead") in CLAUDE.md but still present. Contains only re-exports of core/types.py.
Why it matters: New code might accidentally import from models/ instead of core/types.py, creating inconsistency.
Blast radius: Import confusion.
Fix: Remove the models/ directory. Add an import alias if any code still references it.
[SEVERITY: MEDIUM] — Testing Gaps > No WebDAV Tests
File: filesystem/webdav.py (~320 lines)
What: Zero test coverage for the entire WebDAV filesystem implementation.
Why it matters: WebDAV is an alternative production deployment target. Any bug in PROPFIND parsing, path construction, or auth handling would go undetected.
Blast radius: All WebDAV deployments.
Fix: Add test suite with mocked aiohttp responses covering CRUD operations, auth failures, and XML parsing.
[SEVERITY: MEDIUM] — Error Handling > WebDAV __del__ with asyncio
File: webdav.py:325-328
What: __del__ calls asyncio.create_task(self.cleanup()) which requires a running event loop. During garbage collection, there may be no event loop, causing a silent failure and session leak.
Why it matters: aiohttp sessions that aren't properly closed leak file descriptors and TCP connections.
Blast radius: WebDAV deployments under load.
Fix: Remove __del__. Rely on explicit cleanup() calls (already done in batch_processor). Add async with context manager support instead.
[SEVERITY: LOW] — Dead Code > Legacy Interfaces
File: interfaces.py
What: IDetectionStrategy, IDocumentProcessor, IOCRClient are defined but never implemented or used. ISplittingAgent is only used in archived/.
Why it matters: Dead interfaces suggest an abandoned architecture that creates confusion.
Blast radius: Developer understanding.
Fix: Remove unused interfaces. Keep IVisionClient (still used by services/vision_client.py).
[SEVERITY: LOW] — Dead Code > SplittingServiceFactory
File: factories.py
What: SplittingServiceFactory is a stub that only raises RuntimeError("Use MicroAgentFactory instead").
Why it matters: Dead code with a runtime landmine.
Blast radius: This file only.
Fix: Remove the class.
[SEVERITY: LOW] — Testing Gaps > Batch Processor Has 1 Test
File: test_batch_processor_polling.py
What: Only tests _cleanup_completed_jobs. No tests for .lock detection, .fertig/.error creation, retry logic, or the actual processing pipeline.
Why it matters: The batch processor is the primary production entry point. Changes to the orchestration logic have no safety net.
Blast radius: All batch processing correctness.
Fix: Add tests for the full lifecycle: lock discovery → processing → fertig/error markers.
[SEVERITY: LOW] — Code Smell > Hardcoded Constants Without Names
File: register_detection.py
What: Magic numbers scattered: 0.99 (Trennblatt confidence), 0.95 (edge holes confidence), 0.5 (weighted threshold), 4 (hole count threshold).
Why it matters: Hard to find and update. Easy to introduce inconsistency.
Blast radius: Register detection.
Fix: Extract to named constants at module level (e.g., TRENNBLATT_CONFIDENCE = 0.99).
Executive Summary
Overall Risk Assessment: MODERATE

Findings by Severity:

Critical: 0
High: 4
Medium: 8
Low: 4
Top 10 Highest-Priority Fixes (ranked by blast radius x severity):

Add authentication middleware to API endpoints (HIGH, system-wide)
Add path containment check in LocalFilesystem._resolve_path() (HIGH, all filesystem ops)
Make max_parallel_batches configurable; default to 1 (HIGH, all batch performance)
Add tests for _check_definitive_overrides() (HIGH, register correctness)
Remove dependency-injector from pyproject.toml (MEDIUM, build/deploy)
Delete 5 dead functions from image_utils.py (MEDIUM, developer clarity)
Fix stale weight comment in dependencies.py (MEDIUM, developer understanding)
Remove detect_without_prefilter() dead method (MEDIUM, code clarity)
Add WebDAV test suite (MEDIUM, deployment safety)
Fix WebDAV __del__ session leak (MEDIUM, production reliability)
Systemic Patterns Observed:

Legacy code not cleaned up — models/, interfaces.py, SplittingServiceFactory, archived agents still present. Code was refactored from monolith to micro-agents but artifacts remain.
Performance tuning parameters hardcoded — max_parallel_batches, magic confidence thresholds. Should be configurable.
Test coverage skews to unit tests — Strategy-level tests are strong, but orchestration (batch processor, override logic, WebDAV) is under-tested.
Positive Observations:

Clean separation of concerns: strategies, agents, providers, filesystem are well-decomposed with proper abstractions.
Defensive coding in register detection: content veto, pre-filter optimization, and weighted combination prevent naive false positives.
Security-conscious API validation: path traversal protection, file type checks, and upload directory allowlists are solid.
Recommended Next Steps:

Immediate: Restrict CORS origins and add API key auth. Fix stale comment.
Short-term: Add override logic tests, remove dead code, make max_parallel_batches configurable.
Long-term: Extract a single NoOp provider, decode images once per page, add WebDAV tests, remove models/ package.