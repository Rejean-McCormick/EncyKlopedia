# EncyKlopedia V10

**Software baseline:** `10.0.0-rc.4`  
**Implementation notes:** [RC4 — recovery of useful V9 operational capabilities](../docs/v10/RC4_CUMULATIVE.md); [RC3 — explicit local transfers and grouped returns](../docs/v10/RC3_CUMULATIVE.md); [RC2 — local safety and qualification](../docs/v10/RC2_CUMULATIVE.md); [RC1 — durable Station, portable reference imports and private package download](../docs/v10/RC1_CUMULATIVE.md); [DEV.12 — intellectual follow-up and field preflight](../docs/v10/DEV12_CUMULATIVE.md); [DEV.11 — global sequential pilot and intellectual review](../docs/v10/DEV11_CUMULATIVE.md); [DEV.10 — reference citations and portable private consolidation package](../docs/v10/DEV10_CUMULATIVE.md); [DEV.9 — single-operator branch pilot](../docs/v10/DEV9_CUMULATIVE.md); [DEV.8 — discovery context, complementary campaigns and recovery](../docs/v10/DEV8_CUMULATIVE.md); [DEV.7 — branch discovery, FOUNDATION checkpoints, LINK and consolidation handoff](../docs/v10/DEV7_CUMULATIVE.md); [DEV.6 — indexed dossier discovery, definition return guards and campaign screening](../docs/v10/DEV6_CUMULATIVE.md); [DEV.5 — resumable documentary campaigns and evidence review](../docs/v10/DEV5_CUMULATIVE.md); [DEV.4 — local Station, library, maturity and SmartAudit](../docs/v10/DEV4_CUMULATIVE.md); [DEV.3 cumulative — operations, reuse and documentary workflow](../docs/v10/DEV3_CUMULATIVE.md), including [DEV.2 — dossier registry and private production](../docs/v10/DEV2_IMPLEMENTATION.md). The full target is not yet implemented.

EncyKlopedia builds a structured, interconnected encyclopedic heritage of native Kristals using Wikipedia as the documentary corpus, Wikidata as an external semantic anchoring infrastructure, UNESCO as a documentary classification, and Arketype for the intellectual organization of individual Kristals.

## Canonical target documentation

Read [the complete V10 target-system specification (French)](../docs/v10/SYSTEME_CIBLE.md) before designing or changing V10. It defines the intended system, the preservation and reuse of V9/V10 capabilities, component boundaries, acceptance criteria, and the distinction between implementation and target.

The previous README is preserved verbatim as [dev.1 implementation reference](../docs/v10/REFERENCE_DEV1.md). It documents executable commands and known limitations. The existing V9 documentation remains a historical technical reference; V9 runtime contracts do not automatically become V10 requirements.

## Three production phases

- **FOUNDATION:** establish and incrementally enrich the Human Mesh of people, contributions, works, institutions, places and events.
- **MESH:** expand the semantic neighbourhood and construct the encyclopedic backbone: 7 UNESCO domains, 88 branches and 4,500 initial candidate folders, one per concept in the pinned local catalogue. Each candidate has its own intellectual scope, dimensions, verified Arketype selection or explicit reserve, and acquisition plan. Branch membership does not prescribe internal structure.
- **MASSIVE:** acquire and enrich the defined Kristals at scale using the existing Skope, Kristalizer and Authoring Kit mechanisms. Reuse source observations across relevant Kristals without suppressing multiple intellectual memberships.

DEV.2 implements the dossier registry, versioned reviewed definitions, branch work packets and handoff to private MASSIVE batches. DEV.3 adds scope-only reserves, contextual SEL/NOISE previews, documentary repair candidates, prior context, source reuse, bounded neighbourhood discovery, serial queues and local inventory. DEV.4 adds a local interactive Station, a pinned reference library using V9 FTS5, scoped maturity indicators and SmartAudit reports. DEV.5 adds resumable SEL–ENR campaigns, pinned counter-review packets and a dossier-level documentary evidence register. DEV.6 adds bounded indexed dossier discovery, optional pinned definition returns, operational dossier progress and pinned NOISE previews within documentary campaigns. DEV.7 adds persisted branch discovery, indexed FOUNDATION checkpoints, an explicit LINK route, optional discovery contexts for definition missions and a private consolidation handoff. DEV.8 joins bounded discovery observations to SEL–ENR, supports complementary campaigns restricted to unresolved sources, recovers interrupted SEL imports, and extends SmartAudit. DEV.9 adds a resumable branch first-pass pilot delegating to the existing definition, acquisition and documentary campaign engines; it stops for explicit AI returns, and reports deferred dossiers without treating them as completed. Systematic intellectual definition and Arketype assignment remain work to perform against the actual catalogues. The eight existing scientific definitions are inputs to reuse and verify. Do not create a competing native Kristal format, taxonomy, dictionary or acquisition engine.

## Current executable baseline

```text
python ENCYK_V10.py --collection <private-root> --help
```

Available commands: `run`, `status`, `mission`, `import-enr`, `mesh-init`, `mesh-status`, `mesh-show`, `mesh-draft`, `mesh-define`, `mesh-work`, `mesh-import`, `mesh-neighbours`, `branch-queue`, `run-queue`, `select-documents`, `import-sel`, `noise-preview`, `audit-enr`, `repair-enr`, `import-repair`, `inventory`, `station`, `library-compile`, `library-search`, `library-export`, `maturity`, `smartaudit`, `campaign-create`, `campaign-status`, `campaign-next`, `campaign-context`, `review-enr`, `import-review`, `review-status`, `dossier-evidence`, `dossier-discover`, `dossier-progress`, `discovery-create`, `discovery-next`, `discovery-status`, `discovery-report`, `link-discover`, `consolidation-handoff`, `pilot-create`, `pilot-status`, `pilot-next`, `pilot-import`, `pilot-defer`, `pilot-resume`, `pilot-cancel-packet`. The existing implementation performs bounded private three-phase production, exact indexed source reads, native candidate construction, Framework batch checks, immutable receipts and documentary ENR missions. It does not establish full independent v11 qualification, canonical admission, automatic publication, or a fully defined and acquired 4,500-Kristal collection. See the dev.1 reference and the full target specification for configuration, commands, technical limitations and the next implementation work.

All development must respect the current Kristal ecosystem constitution and the owner's approved alignment decisions. Work locally, preserve identities, evidence, source generations and completed batches; publish only with explicit authorization.

## DEV.10

`definition-readiness` verifies optional exact, pinned reference citations without qualifying intellectual suitability. `consolidation-package` exports a private, hash-verified transport ZIP; `verify-package` checks its integrity without extracting it. Neither operation changes native knowledge or authorizes publication. See [DEV.10](../docs/v10/DEV10_CUMULATIVE.md).

## DEV.11

`global-create`, `global-status`, `global-next`, `global-import` coordinate existing branch pilots in sequence. `intellectual-work`, `intellectual-import`, `intellectual-status` support explicit versioned review against documentary evidence. `DEMARRER_ENCYK_V10.ps1` starts the local Station. See [DEV.11](../docs/v10/DEV11_CUMULATIVE.md).

## DEV.12

`intellectual-followup` lists explicitly reviewed gaps and acquired source candidates. `intellectual-campaign` starts an ordinary SEL–ENR campaign pinned to a review, chosen dimensions and source revisions. SmartAudit includes global pilots and review freshness (deep mode); `terrain-check` provides a read-only preflight. See [DEV.12](../docs/v10/DEV12_CUMULATIVE.md) and [the field recipe](../docs/v10/QUALIFICATION_TERRAIN_V10.md).

## RC1

The Station keeps job history and resumes observation of a surviving worker. The `library-compile --bundle` mode accepts an explicitly hashed ZIP; private consolidation packages can be downloaded from Station after successful export. See [RC1](../docs/v10/RC1_CUMULATIVE.md). Field qualification remains necessary.

## RC2

The local collection guard rejects known source and registry overlaps before writes or partner imports. Reference bundle names must be portable to Windows. `QUALIFIER_ENCYK_V10.ps1` runs the read-only preflight followed by the synthetic test suite with explicitly configured partners, preserving logs. See [RC2](../docs/v10/RC2_CUMULATIVE.md).

## RC3

`import-returns` delegates grouped documentary returns to the existing importers. `library-input-pack` prepares a hashed ZIP of explicitly staged reference files. Station transfers use the V9 Windows clipboard primitive with manual fallback. See [RC3](../docs/v10/RC3_CUMULATIVE.md) and [configuration example](../docs/v10/config.v10.example.json). No external or industrial qualification implied.

## RC4 — V9 operational recovery

New SEL, ENR and repair mission ZIPs embed the unchanged V9 offline SDK. ENR includes bounded, reference-only Human Mesh observations. New documentary campaigns may use a reviewed, reversible batch-local NOISE calibration (`noise-calibrate`, `noise-activate`, `noise-deactivate`, `noise-status`). `refill-review` exposes pinned discovery reserves; `run --phase MASSIVE --refill-campaign ... --refill-qid ...` delegates explicitly approved candidates to the existing acquisition pipeline. Repeated complements with identical reserves and no new exact claim/evidence occurrences require an explicit override reason. `smartaudit-export` exports the audit with actual measured job timings when available. All these functions are accessible in Station. See [RC4](../docs/v10/RC4_CUMULATIVE.md).
