# yadgar proto — the shared contract

Under D16 these `.proto` files are **the artifact shared across every module
repo** — not a Rust crate. `buf breaking` gates them in CI against the previous
tag, so D15's additive-only rule is enforced structurally rather than by
discipline.

Status: **v1, not ratified.** The shapes are settled enough to build against and
will change additively; O6 tracks ratification. Every non-obvious choice cites
the decision it comes from, recorded in
[`yadgarhq/docs`](https://github.com/yadgarhq/docs) —
`architecture-decisions-2026-08-29.md`, D1–D58.

## Consuming this

Depend on a tag, never on `main`. One binary serves every live major
concurrently (D15), and the version is part of the service name
(`task.v1.TaskDbService`), not a header.

## What is here

| Path                       | Contents                                                                                                                                                                         |
| -------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `yadgar/common/v1`         | `Meta`, `Visibility`, `Scope`, `ScopeProjectClass`, `Idempotency`, `Level`, `InheritedSetting`, `SettingValue`, `SettingScope`, `StoreRefusalReason` — imported by everything    |
| `yadgar/memory/v1`         | `Memory` + `MemoryDbService` — ranked, implements the provider contract                                                                                                          |
| `yadgar/memoryapi/v1`      | `MemoryService` — the logic API over `MemoryDbService`, served by `memory`                                                                                                       |
| `yadgar/wiki/v1`           | `WikiPage` + `WikiDbService` — ranked; `ListWikiPages`, `ListWikiPageVersions`, `GetWikiPageVersion`, `LookupWrite`, `SearchWikiPages`, `GetWikiPageSection`                     |
| `yadgar/wikiapi/v1`        | `WikiService` — the logic API over `WikiDbService`, served by `wiki`; `SubmitWikiPage` is the queued create; `BodyPatch`; `wiki` also serves `WriteSinkService`                  |
| `yadgar/adr/v1`            | `Adr` + `AdrDbService` — addressed, deliberately no provider                                                                                                                     |
| `yadgar/adrapi/v1`         | `AdrService` — the logic API over `AdrDbService`, served by `adr`                                                                                                                |
| `yadgar/task/v1`           | `Task` + `TaskDbService` — addressed                                                                                                                                             |
| `yadgar/recall/v1`         | `RetrievalProviderService` fanout contract + `RecallService`                                                                                                                     |
| `yadgar/embed/v1`          | `EmbedService` — `Embed` turns texts into L2-normalised vectors for one model                                                                                                    |
| `yadgar/rank/v1`           | `RankService` — cross-encoder `Rerank` over the union recall collects                                                                                                            |
| `yadgar/audit/v1`          | `WriteEvent` / `ReadEvent` / `AuthEvent` + `AuditDbService`                                                                                                                      |
| `yadgar/auditapi/v1`       | `AuditService` — the logic API over `AuditDbService`, served by `audit`; `ListAuthEvents`                                                                                        |
| `yadgar/project/v1`        | `Project` + `ProjectDbService` + `ProjectService` — hierarchical paths, `ResolveProject`, both tiers in one file                                                                 |
| `yadgar/tag/v1`            | `Tag` + `TagDbService` — the canonical vocabulary, `ResolveTags`                                                                                                                 |
| `yadgar/tagapi/v1`         | `TagService` — the logic API over `TagDbService`, served by `tag`                                                                                                                |
| `yadgar/agentprompt/v1`    | `AgentPrompt` + `AgentPromptDbService` — addressed, no provider; `SyncAgentPrompts`                                                                                              |
| `yadgar/agentpromptapi/v1` | `AgentPromptService` — the logic API over `AgentPromptDbService`, served by `agent-prompt`; `SyncAgentPrompts`                                                                   |
| `yadgar/block/v1`          | `Block` + `BlockDbService` — addressed, deliberately no provider; `ListBlocks`, `ResolveBlocks`, `SyncBlocks`                                                                    |
| `yadgar/blockapi/v1`       | `BlockService` — the logic API over `BlockDbService`, served by `block`; `SyncBlocks`                                                                                            |
| `yadgar/profile/v1`        | `Preference` + `ProfileDbService` — opaque per-user blobs                                                                                                                        |
| `yadgar/viz/v1`            | `Dashboard` + `VizDbService` — coexisting, not resolved                                                                                                                          |
| `yadgar/queue/v1`          | `Notice`, `WriteJob` + `QueueDbService` — the write intake (`EnqueueWrite`, `ClaimWrites`, `SettleWrites`), notice delivery, four `WriteTarget`s and the seal                    |
| `yadgar/queueapi/v1`       | `QueueService` + `WriteSinkService` — the logic API over `QueueDbService`, served by `queue`; a sink names the record a refusal collided with in the trailer `yadgar-target-urn` |
| `yadgar/heatdb/v1`         | `HeatDbService` — the single-runner lease of heat: `AcquireLease`, `RenewLease`, `ReleaseLease`                                                                                  |

Package naming (ADR-1652): a module with no `-db` twin names its package `<x>/v1`
(`recall/v1`, `rank/v1`). The `api` suffix appears only where a `-db` twin owns the
bare name (`memoryapi/v1` beside `memory/v1`).

`Bookmark` follows `yadgar/adr/v1` exactly (addressed, no provider).
`Entity` / `Relationship` follow `yadgar/memory/v1` (ranked, graph-scored). They
are omitted only to keep the draft reviewable. `AgentPrompt` and `Block` are no
longer omitted: see `yadgar/agentprompt/v1` and `yadgar/block/v1` above.

Verified with `buf lint` and `buf build` (buf 1.72.0) — both clean, re-run after the
D39–D46 amendments. The directory
layout mirrors the package path and services carry the `Service` suffix because
buf's `STANDARD` lint set requires both; `Db` is kept in the name to say which
half of a logic/`-db` twin pair the service is. In `yadgar/project/v1` that
suffix is the only thing separating them: it is the one file carrying both
halves, because the storage boundary took the package name first — the note
above `ProjectService` in that file carries the reasoning.

## Conventions

- **Envelope in 1–15.** Those field numbers encode in one byte and appear on
  every row of every store. 13–15 are reserved for envelope growth; entity
  fields start at 16.
- **Every mutating rpc carries `Idempotency`** (D9) — a retrying load balancer
  will deliver a write more than once. A repeated key is a **replay**: it returns the
  original outcome and is never reported as a failure, or an instance told its write
  failed will "fix" it by writing a duplicate.
- **Every update carries `expect_version`** (D8). Mismatch is
  `FAILED_PRECONDITION`; the caller re-reads, recomputes, retries.
- **Four exceptions to both rules: `SyncProjects`, `HeatDbService`, memory `SetEmbedding` and wiki's forget marker.**
  `SyncProjects` (`yadgar/project/v1`, ADR-0936) carries no `Idempotency` and no
  `expect_version`. The verb is idempotent by convergence: the same declaration
  applied twice changes nothing the second time. A D9 key would be wrong, not
  redundant: after a database restore, a replayed key returns the stored
  response and skips the convergence the restore needs. And the caller holds a
  declaration, not a row it read, so it has no version to expect. The store
  serialises concurrent syncs with a lock on a sentinel row instead.
  `HeatDbService` (`yadgar/heatdb/v1`, ADR-1722) carries no `Idempotency`, no
  `expect_version` and no `Scope`. The holder name is the key: each verb is
  idempotent by its holder, and the row is a compare-and-set on the holder name
  and the expiry.
  `SetEmbedding` (`yadgar/memory/v1`, ADR-1639) carries no `Idempotency` and no
  `expect_version`. It writes only when the row's version equals `for_version`,
  and it does not change the version. The verb is idempotent by convergence: a
  repeat with the same payload writes the same values again. A version mismatch
  answers `written = false`, not `FAILED_PRECONDITION`.
  `ListPendingForgets` and `RecordForgetEnqueued` (`yadgar/wiki/v1`, wiki plan
  WO10 (f2), ADR-1918) carry no `Idempotency`, no `expect_version` and no
  `Scope`. Their caller is wiki's forget loop, a timer with no user, and
  wiki-db admits only the `wiki-caller` leaf. `RecordForgetEnqueued` is
  idempotent by convergence: it only moves a tombstone's marker from unset to
  set, and only for the version it names.
- **One exception to D8 only: memory `AdjustHeat`.** `AdjustHeat`
  (`yadgar/memory/v1`, ADR-1637) carries no `expect_version`. It computes
  `heat := heat * decay + delta` in one atomic statement and does not change
  `version`. ADR-1637 calls it "a stated exception to D8, like tag's usage count." It still carries `Idempotency` (D9), so it is not an exception to
  D9. Its replay is bounded (ADR-1722 BGQ11). memory.proto states the rule: "A
  replay is promised only within the replay window; memory-db prunes older
  AdjustHeat claims." A repeated key after its claim is pruned moves heat again.
- **A write returns `Meta`, never the entity** (D48). The caller sent the content;
  what it cannot know is the assigned id, version and timestamps. `adr` and `task`
  add `number`, for the same reason. Echoing the body charges an agent client twice
  for bytes it already holds. Exception: `SyncProjects` writes many rows in one
  call and returns five counts (inserted, updated, archived, reactivated,
  unchanged) instead of a `Meta`.
- **`Scope` is attested, never self-declared.** The gateway derives it from the
  request's credentials. A caller cannot claim a `team_id` it is not in.
  Exception: `SyncProjects` (ADR-0942, open). Its caller is the seeder, and no
  gateway is on that path. The seeder sends a fixed principal,
  `yadgar:system:seeder`, and a `request_id` it mints per sync. `project`
  checks the principal against the seeder's client certificate. `project_id`,
  `team_ids`, `instance_id` and `project_class` are empty and ignored.
- **Batch reads exist on every module** so a fanout never becomes an N+1 across
  the network — the specific risk D5's coarse-API rule exists to prevent. Their limit
  is **derived from bytes, not declared as a count** (D56): gRPC's 4 MB default message
  size binds long before MariaDB's 16 MB `MEDIUMTEXT`, so a `-db` that would overflow
  returns `RESOURCE_EXHAUSTED` naming how many it could have returned. A uniform sanity
  cap rejects absurd requests early, but it is not the mechanism.
- **One delete verb**, owner-only, soft (D26). No unshare rpc, no erase rpc.
  Physical removal is administrative.
- **Services are coarse:** one rpc = one business operation = one transaction
  (D5). No generic query rpc, no exposed `begin`/`commit`.

## The two load-bearing pieces

**`recall/v1` is what makes "no shared substrate" work.** Each searchable module
implements `RetrievalProvider` over its own store; the orchestrator fans out and
reranks the union. Two details carry the design:

- the query embedding is computed **once** and passed to every provider, so N
  providers do not each re-embed the same text;
- providers return a `snippet`, because making the orchestrator fetch text for
  reranking would reintroduce the N+1 the batch rpcs exist to avoid.

Provider scores are explicitly **not** comparable across providers. Comparability
comes from the cross-encoder scoring the union uniformly. `ScoreKind` is for
diagnosis and weighting, never for ordering across sources.

**`audit/v1` splits by guarantee, not by taste.** Write events go through a
transactional outbox and cannot be lost. Read events are published
fire-and-forget because a read has no transaction to attach to — so a gap in the
read stream is not evidence a read did not happen.

## Open

- ~~**ID scheme.**~~ **RESOLVED by D42.** UUID-in-URN everywhere: UUIDv7 for
  generated records, UUIDv5 over namespace + source path for seeded ones, so
  re-seeding updates in place rather than duplicating (D35). `Adr.number` and
  `Task.number` stay as separate integer sequences — they are scoped human
  references, not identity. Names carry no uniqueness anywhere.
- **`provenance_agent`** sits on `Memory` only. Whether it belongs in `Meta` is
  undecided — see D12.
- **Reverse crossrefs** (O4). `WikiPage.links` holds outbound edges only, so
  "what links here" is a fanout until a decision is made.
- ~~**Not yet drafted.**~~ `project/v1`, `tag/v1`, `profile/v1`, `viz/v1` and
  `queue/v1` are now drafted and pass `buf lint` / `buf build`. Not ratified.
- **Still undrafted.** `config/v1`, which shrinks to reads only under D43, and the
  `Maintain` rpc D40 requires on every `-db`.
- **Pagination** uses page-token strings; the token format is unspecified.
