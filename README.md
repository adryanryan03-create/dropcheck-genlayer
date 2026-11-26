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

State: one `TreeMap` store (`drops`) with sequential string ids; each
record keeps the submitter address, the source URL, and the five
verified term fields.

| Method | Type | Description |
| --- | --- | --- |
| `check_drop(url)` | write | Render `url`, extract the project terms, store them if consensus agrees and a project is named. |
| `get_drop(drop_id)` | view | Return `{submitter, url, project_name, chain, deadline_or_launch, cost_model, eligibility_summary}` for a stored record (id as string). |
| `get_drop_count()` | view | Number of stored records. |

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

- `drop_check.py` — the Intelligent Contract (single file, no
  dependencies beyond the GenLayer Python SDK).
- `TESTING.md` — manual test plan for Studio/StudioNet.
- `README.md` — this document.
