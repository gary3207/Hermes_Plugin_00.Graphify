---
name: graphify-context
description: Use when changing code. Find reuse and impact first.
version: 0.2.2
license: MIT
platforms: [windows]
---

# Graphify code context

This Plugin is current-Profile-only. No scheduler, watcher, automatic Profile deployment, MCP or editing gate.

## Resolve configuration

1. Confirm the task's real project root, not the Profile home. Run `hermes graphify status` to obtain the configured Graphify root and health. For a named Profile invoke its CLI in that same Profile; never switch another Profile's configuration.
2. Read `<graphify_root>/00_Index.md` and the matched project's `00_Project.md`, authored `10_Architecture.md` and `20_Reuse.md`. Never ingest the whole graph as prompt context.
3. Missing configuration: load `graphify-context:setup`. Do not invent a Vault. A remote terminal must be separately installed/configured on that host; local paths are not automatically remote paths.

## Code workflow

- If freshness is uncertain, run `hermes graphify sync --project "<actual-project-root>"` once before substantive work.
- Budget the enclosing invocation for scan, staging, extraction, final verification and global publication. Resolve the configured project extraction limit first; never wrap a 600-second extractor in a fixed 90/360-second command. Use tracked background execution when the whole budget exceeds the tool's foreground ceiling, and read its completion instead of starting a duplicate writer.
- Search all projects for existing equivalents: `hermes graphify query "<feature>"`.
- Trace the real project: `hermes graphify explain "<symbol>" --project "<actual-project-root>"` and `hermes graphify affected "<symbol>" --project "<actual-project-root>"`.
- Read relevant original definitions and ALL callers. Similar names are candidates, not equivalent behavior; AST extraction can miss dynamic dependencies.
- Reuse existing code, make the smallest appropriate change and run real tests.
- After source changes refresh only that project with `hermes graphify sync --project "<actual-project-root>"`. No commit/stash/clean requirement.
- Update Architecture/Reuse only for verified contracts or reusable behavior. Keep user-authored notes, decisions and evidence separate from generated indexes.

## Limits and safety

- v0.2 analyzes supported code under project `source/`, preserving the current integration's scope. It does not automatically relocate an existing src/lib/root layout. If that project's code lives elsewhere, report the unsupported scope and use original search/tests instead of claiming it was indexed.
- Source/cache/vendor/build/runtime/authentication files are excluded. Graphify extraction is code-only with one worker and no LLM semantic extraction.
- Graphs retain project namespaces, directed and parallel relations. Equal names never fabricate cross-project dependencies. A project without supported source gets a project node, not invented code.
- Local extraction is not guaranteed redaction: hardcoded secrets can appear in labels. Do not publish Vault graphs or caches in Git.
- Windows long sources are scanned/read with extended paths; long extraction staging paths use unique short aliases with original source locations and file labels restored. No source files are silently omitted. Verify path-based imports in original code because staging aliases may miss those links; this does not fix host dependency-installation path limits.
- Failure, stale output, missing dependency or busy lock: continue original source search and tests. Do not add approval gates or deny code edits.
- Do not treat legacy project instructions that name unregistered Graphify MCP tools as prerequisites. Use the same source-search fallback and preserve existing Hermes approvals.
- Read JSON `success` and `errors`, not just exit status. Check `indexed_at`, source fingerprint, graph hash and original source locations. Graph success is not test success.
- Optional current-Profile settings are `extract_timeout_seconds` (positive integer; default300), `project_extract_timeout_seconds` and `source_exclusions` (exact project-ID mappings). Follow README configuration instructions; do not copy another machine's personal IDs or generated-directory rules.
- Confirm a generated copy's producer before narrowing coverage. Keep maintained tests/worktrees and verify retained paths match extracted sources. Source exclusions never imply permission to delete files.
- Each project/global output is checked against the native512MiB UTF-8 read limit before publication. A rejected output retains its last graph; project/global writes are separate, so inspect the complete errors and an actual global query. Longer timeouts or splitting then recombining do not resolve final-size limits.
- Use `error_details` and new metadata `extract_seconds`, `extract_timeout_seconds`, `graph_bytes` to distinguish timeout, size and source-change failures without persisting raw extractor output. Discovery-only success never proves current source freshness.
- Read `last-sync.json` and `sync-progress.json` separately from discovery/last-run results. Stage timing is recorded at transitions only; a running receipt without completion is unconfirmed. Windows internal command timeouts report `cleanup_confirmed`; external operator termination does not guarantee descendant cleanup. Check owned process/lock state before retrying.
- Unchanged global inputs can skip parse/merge/serialization, but actual input/output hashes, ownership and size checks still run. Metadata-only changes still update manifests; a fast path is not proof that current source was indexed.
- Keep changed-project extraction fresh and single-worker: native 0.9.77 AST-cache replay retained a stale caller import endpoint after callee deletion in the equivalence fixture. Do not enable native cache replay, changed-files-only extraction or parallelism merely to bypass a timeout.
- Preserve `.graphify-owner.json` with the Vault for same-destination reinstall. Never delete/edit the ledger to bypass ownership conflicts. A manual edit to generated output fails closed; authored Architecture/Reuse is preserved.
- Same-machine multiple manually installed Profiles can reference one destination. Multi-PC concurrent writing through cloud sync is not supported; use one writer or separate output folders.
