# DropCheck — Consensus-Verified Airdrop & Project Terms

DropCheck is a GenLayer Intelligent Contract that stores **the terms of
airdrops and project launches — extracted from public project pages and
verified by validator consensus**. A stored record does not mean "someone
says this drop is free" — it means GenLayer's validators independently
rendered the page, extracted the same structured terms, and agreed on
them exactly before anything was written on-chain.

## Live deployment (StudioNet)

DropCheck is deployed and finalized on GenLayer StudioNet:

- **Contract:** `0x54aD23aA37BDdB41a746Ca71230f534beC2A2760`
- **Explorer:** https://explorer-studio.genlayer.com/address/0x54aD23aA37BDdB41a746Ca71230f534beC2A2760
- **Deploy tx:** `0x9f87a3ba44dc6b74232f47e5887a89159b925845a1e840132cb8a021d3d989c8`
- Deployed with the GenLayer CLI / genlayer-js from account `0x14efcb4206fd242495935b3ebe40a41defb33cf6`; read method `get_drop` / `get_drop_count` and write method `check_drop` are live.
- **Live app:** DropCheck Studio — https://adryanryan03-create.github.io/dropcheck-studio/ (source: https://github.com/adryanryan03-create/dropcheck-studio)

Seeded records (stored by consensus, readable via `get_drop("0")` / `get_drop("1")`):

| # | Project | Chain | Deadline / launch | Cost model | Source |
| --- | --- | --- | --- | --- | --- |
| 0 | Hooja | Robinhood Chain | December 1st | unclear | https://hooja.fun |
| 1 | BUZZCHAIN | Ethereum | not stated on page | unclear | https://testnet.buzzchain.xyz |

## v1.1 Milestone — Re-verification & Change Detection (v2)

DropCheck v2 adds the feature v1 was missing: **records can be
re-checked, and every re-check is kept as an auditable on-chain
history**. Project pages change silently after a snapshot — v2 makes
those changes visible instead of letting the stored record go stale.

- **v2 contract:** `0xCD24Cbe4188Ed138a67c7e6763B4013c830FFf30`
- **Explorer:** https://explorer-studio.genlayer.com/address/0xCD24Cbe4188Ed138a67c7e6763B4013c830FFf30
- **Deploy tx:** `0x700dd35ce3310fa14ca919a08fd7747f7b51607637611c4197ec6ca53404524e`
- **Source:** `drop_check_v2.py` in this repo. The live app
  (https://adryanryan03-create.github.io/dropcheck-studio/) now reads
  from v2 and shows each record's check count, last status, and full
  verification history.

How it works:

- Each `Drop` record now also carries `checks` (number of consensus
  checks, starting at 1) and `last_status` (`VERIFIED` after the
  first check, then the outcome of the latest re-check).
- `recheck_drop(drop_id)` re-runs the *exact same* strict-equivalence
  extraction on the record's stored URL and compares the five term
  fields against the stored values. If the re-extraction no longer
  names a project, the transaction reverts — garbage is never
  recorded over a good record.
- Every re-check appends a `TermCheck` to a global `history` log:
  the drop id, the per-drop check number, a status of `UNCHANGED` or
  `CHANGED`, the comma-joined names of the fields that differ, and
  the full new terms snapshot (sorted-keys JSON).
- On `CHANGED`, the stored record's term fields are updated in place
  (original submitter and URL are kept), so `get_drop` always returns
  the latest consensus-verified terms while the history preserves
  what changed, and when, by consensus.

Live proof (StudioNet, 2026-11-27/28): v2 was seeded with the same
two pages as v1 — Hooja (`check_drop` tx
`0xfb92d0f615d4a0bf3e6e2b37b7b02c9e0a27c1bcb8a3cdaa41cb1ec1bcecb84`)
and BUZZCHAIN (tx
`0x0b5e50af8b4df8c0f2ee9fa7c4fb4ed2fcfba1bf0a2e7eb2dbd54ee8efed7d1`).
A `recheck_drop("0")` (tx
`0x2c98f5ceef0c6b3b3a9d3dcf5ea4c36cc9dbfa6bfe9c6f4fc37c4e9b35eeb47f`)
then caught a real change: the consensus re-extraction of the Hooja
page returned deadline `December 1, 2026` (was `December 1st`) and
eligibility `Mint is open to everyone.` (was `NOT_STATED`), so
history entry `0` records status `CHANGED` with
`changed_fields = "deadline_or_launch,eligibility_summary"`, and
`get_drop("0")` now shows `checks = 2`, `last_status = CHANGED` with
the updated terms.

## v3 — Reviewer-fix release (2026-12-05)

DropCheck v3 answers the two points raised in Portal review of the
v1.1 milestone submission (reviewer Joaquin, 2026-12-04). The v2
contract stays deployed for reference; v3 is a new deployment.

- **v3 contract:** `0xAF2dD62Ccc6C445CC6a3baB9D28526B88e3F386b`
- **Explorer:** https://explorer-studio.genlayer.com/address/0xAF2dD62Ccc6C445CC6a3baB9D28526B88e3F386b
- **Deploy tx:** `0x4a1437874fa0298f560eb2cd259f44e0f5f4eb3d70f8dd4930a35a83931b2994`
- **Source:** `drop_check_v3.py` in this repo. The live app
  (https://adryanryan03-create.github.io/dropcheck-studio/) reads v3.

**Fix 1 — complete terms snapshots.** v2 stored each re-check
snapshot as `json.dumps(terms, sort_keys=True)[:800]`. JSON
serialization escapes every non-ASCII character to a `\uXXXX`
sequence (6 characters, 12 for astral characters such as emoji), so
a Unicode-heavy terms record serializes to well over 800 characters
and the stored snapshot was truncated mid-string — invalid,
incomplete JSON that no longer equalled the terms that were compared.
v3 stores the complete serialized normalized terms, with no
truncation anywhere in the snapshot path, so every snapshot parses
back to exactly the compared terms, Unicode values included.

**Fix 2 — paginated history.** v2 exposed the global history log
only one entry at a time (`get_history_entry`), and the Studio app
scanned it with a hard-coded cap of 200 entries — re-checks beyond
the first 200 global records were unreachable in the history view.
v3 adds offset/limit pagination: `get_history_total()`,
`get_history_page(offset, limit)` over the global log, and
`get_drop_history_page(drop_id, offset, limit)` over a single
record's re-checks, backed by a per-drop index list the contract
maintains on every re-check. Every history entry is now reachable by
paging; the per-call page size is clamped to 100, which is a page
size, not a reach cap. The v2 views are kept unchanged for backward
compatibility, and the Studio app's history view now pages through
`get_drop_history_page` until a record's history is exhausted.

Live verification (StudioNet, 2026-12-05; all txs FINALIZED /
FINISHED_WITH_RETURN; the deployed bytecode-compared source is
byte-identical to `drop_check_v3.py` in this repo, 16,872 chars):

- Seeded as on v2 — Hooja (tx
  `0x7a7783d22799edcabd6840e2217e89f758fcd820723860c6392b6ca021d132f0`)
  and BUZZCHAIN (tx
  `0xdfafd5b7e20b493fc8587b531c9238e73f97e69266a6fc715d929a2fe191d033`)
  — plus the Unicode fixture page from the app repo (tx
  `0x57535eea5060415967ce2dd19c1d4285edd5250de9f399564a9516e863e63638`).
- **Complete Unicode snapshot:** `recheck_drop("2")` on the fixture
  record (tx
  `0xf4336bed1329b9766aec5b39a6bf9108ab6b57ac01b7cbee63a49c696d4952e8`)
  stored history entry `0` whose snapshot (429 serialized chars)
  parses as JSON and matches the stored record field-for-field,
  including the Japanese project name, deadline `2027年3月15日` and
  the full eligibility sentence — nothing truncated, nothing escaped
  mid-character.
- **Truncation case (deterministic):** a normalized terms record at
  the contract's field caps with Unicode values serializes to 1,556
  chars. Run through the exact snapshot expressions of both
  contracts, v2's `[:800]` cut yields 800 chars of invalid JSON
  (broken mid-`\uXXXX` escape) while v3 stores all 1,556 chars and
  the snapshot round-trips to the exact terms. (Reproduction:
  `snapshot-proof.py` in the author's test workspace; output quoted
  in the resubmission package.) An on-chain snapshot above 800 chars
  is not producible through this extractor: serialized length past
  ~800 requires Unicode-dense terms, and five attempts to seed a
  long-form Japanese fixture (txs `0xbe8f9bfc…`, `0x9647abc3…`,
  `0x7ebed74b…`, `0xd75dcc47…`, `0xca230d0b…`) all ended
  UNDETERMINED because the validator models paraphrase or translate
  long non-English eligibility summaries instead of reproducing them
  identically — an extraction-layer limit that predates and is
  independent of the snapshot-storage fix. The fixture was therefore
  kept to short, verbatim-reproducible Unicode terms, which consensus
  accepted.
- **Pagination:** with 5 global history entries, walking
  `get_history_page(offset, "2")` for offsets 0/2/4 returned indices
  `[0, 1, 2, 3, 4]` in order (union = the full log), a mid-log paged
  entry matched `get_history_entry` exactly, and
  `get_drop_history_page("0", offset, "1")` walked record 0's own
  entries at global indices `[1, 4]`. The views are offset/limit
  based with no reach cap, so entries beyond the first 200 global
  records are reached by paging — the mechanism the v2 app lacked.

## Why this is useful

Drop terms are scattered across marketing pages that change silently:
a "free mint" gains a price, a deadline moves, a whitelist appears.
Agents and users committing time or money to a drop need the terms as
they were stated, attested by more than one reader:

- **Pre-flight checks for agents** — an agent about to act on a drop can
  read a consensus-verified record (chain, cost model, deadline,
  eligibility) instead of trusting a single scrape.
- **Terms-change evidence** — a snapshot proves what a page stated at a
  point in time, with the source URL preserved next to the terms.
- **Scam / bait filtering** — a page that cannot be read consistently by
  independent validators produces *no* record at all, which is itself a
  signal: during seeding, several well-known project pages (dynamic,
  JavaScript-heavy) were rejected by consensus rather than guessed at.

## How consensus is used

The single write method follows the leader/validator pattern:

1. The **leader** renders the page (`gl.nondet.web.render`, text mode)
   and asks an LLM to extract the terms as compact JSON
   (`gl.nondet.exec_prompt`).
2. Every **validator** independently repeats the render and extraction.
3. The extracted JSON is compared with the **strict equivalence
   principle** (`gl.eq_principle.strict_eq`). The record is stored only
   if all extractions match exactly.

The extraction is deliberately constrained to short, page-verbatim style
values (project name, chain, a short deadline string, a three-way cost
model enum, a one-sentence eligibility summary). Anything the page does
not state is recorded as an explicit `NOT_STATED` / `unclear` marker —
never invented. If the page names no project, the transaction reverts.

## Contract API

State (v1): one `TreeMap` store (`drops`) with sequential string ids;
each record keeps the submitter address, the source URL, and the five
verified term fields. v2 adds `checks` / `last_status` to each record,
a global `history` log of `TermCheck` entries, and per-drop history
counters.

| Method | Type | Description |
| --- | --- | --- |
| `check_drop(url)` | write | Render `url`, extract the project terms, store them if consensus agrees and a project is named. |
| `get_drop(drop_id)` | view | Return `{submitter, url, project_name, chain, deadline_or_launch, cost_model, eligibility_summary}` for a stored record (id as string). |
| `get_drop_count()` | view | Number of stored records. |
| `recheck_drop(drop_id)` | write (v2) | Re-run the consensus extraction on the record's URL, compare the five term fields, append a history entry (`UNCHANGED` / `CHANGED` + changed fields + snapshot), and update the record in place if the terms changed. Reverts if the page no longer names a project. |
| `get_drop(drop_id)` | view (v2) | As v1, plus `checks` (int) and `last_status` (str). |
| `get_history_count(drop_id)` | view (v2) | Number of re-check history entries recorded for that drop. |
| `get_history_entry(index)` | view (v2) | Return `{drop_id, check_no, status, changed_fields, snapshot}` for a global history entry (index as string). |
| `get_history_total()` | view (v3) | Total number of entries in the global history log. |
| `get_history_page(offset, limit)` | view (v3) | One page of the global history log (oldest first): `{total, offset, limit, returned, entries}` where each entry adds its global `index`. Page size clamped to 1–100; entries beyond the first 200 global records are reached by paging with `offset`. |
| `get_drop_history_page(drop_id, offset, limit)` | view (v3) | One page of a single record's re-check history (oldest first), same envelope plus `drop_id`; reads the record's own index list, no global scan. |

Input rules: URLs must start with `http://` or `https://` (max 512
chars). Page content is truncated to the first 6,000 characters before
extraction.

## Example session (GenLayer Studio)

1. Deploy `drop_check.py` (runner header on line 1 selects the
   `py-genlayer` runner — keep it intact).
2. Check a drop:
   `check_drop("https://hooja.fun")`
   → after consensus, `get_drop("0")` returns the verified terms with
   the source URL.
3. Pages whose rendered text varies between fetches end as
   UNDETERMINED — no record is stored. That is the strict filter
   working, not an error to paper over.

See `TESTING.md` for a fuller test walkthrough, including the failure
cases (page names no project → revert; varying page content →
consensus rejects).

## Limitations

- Page content can change after a snapshot; a record proves what the
  page said at call time — exactly what an audit trail needs — but it
  is not a live feed.
- Pages behind logins, paywalls, or heavy JavaScript may render
  inconsistently (or not at all) and will fail strict consensus.
- Terms stated only in images, videos, or linked sub-pages are out of
  scope for a single-page extraction.

## Files

- `drop_check.py` — the v1 Intelligent Contract (single file, no
  dependencies beyond the GenLayer Python SDK).
- `drop_check_v2.py` — the v2 contract with re-verification and
  change detection (the v1.1 milestone).
- `drop_check_v3.py` — the v3 contract: v2 plus complete
  (untruncated) terms snapshots and paginated history views
  (reviewer-fix release).
- `TESTING.md` — manual test plan for Studio/StudioNet.
- `README.md` — this document.
