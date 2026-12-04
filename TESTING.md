# Testing DropCheck

Manual test plan for GenLayer Studio (StudioNet). The contract is a
single file: `drop_check.py`. Keep the runner header on line 1 exactly
as written — the GenVM rejects a deployment without it.

## Setup

1. Open GenLayer Studio (https://studio.genlayer.com).
2. Deploy `drop_check.py` with no constructor arguments.
3. Confirm `get_drop_count()` returns `0`.

## Happy path — check a drop

Call:

```
check_drop("https://hooja.fun")
```

Expected:

- The transaction reaches consensus (leader + validators extract the
  same structured terms from the page).
- `get_drop_count()` returns `1`.
- `get_drop("0")` returns the source URL, your address as submitter,
  project name "Hooja", chain "Robinhood Chain", deadline
  "December 1st", and cost model "unclear" (the page does not state a
  clear price in its rendered text).

Second known-good page:

```
check_drop("https://testnet.buzzchain.xyz")
```

→ record with project name "BUZZCHAIN", chain "Ethereum".

## Failure case — page names no project

Call `check_drop` on a page with no project on it (e.g. a bare
placeholder page). Expected: the transaction reverts with "The page
does not name a project" and no record is stored.

## Failure case — page content varies between fetches

Call `check_drop` on a dynamic, JavaScript-heavy project page (e.g.
`https://flop.finance`). Expected: validators extract differing terms,
strict equivalence fails, and the transaction ends UNDETERMINED with
no record stored. This is by design: DropCheck only stores terms that
independent validators could reproduce exactly.

## Input validation

- `check_drop("example.com")` (no scheme) → reverts: URL must start
  with http:// or https://.
- URLs longer than 512 characters → reverts.
- `get_drop("99")` with no such record → reverts: "Drop not found".
  Note that view ids are strings: `get_drop("0")`, not `get_drop(0)`.

## v2 — re-verification and change detection

Deploy `drop_check_v2.py` instead of `drop_check.py` (same runner
header rule). Live v2 deployment used for the runs below:
`0xCD24Cbe4188Ed138a67c7e6763B4013c830FFf30`.

1. Seed as in the happy path above (`https://hooja.fun`,
   `https://testnet.buzzchain.xyz`). Expected: `get_drop_count()`
   returns `2`, and `get_drop("0")` additionally shows `checks = 1`
   and `last_status = "VERIFIED"`. `get_history_count("0")` returns
   `0`.
2. Re-check a record:

   ```
   recheck_drop("0")
   ```

   Expected: the transaction finalizes, `get_drop("0")` shows
   `checks = 2`, `get_history_count("0")` returns `1`, and
   `get_history_entry("0")` returns the re-check outcome —
   `status` `UNCHANGED` with empty `changed_fields` if the consensus
   re-extraction matches the stored terms, or `CHANGED` with the
   differing field names, in which case `get_drop("0")` also returns
   the updated terms and `last_status = "CHANGED"`.
   (On the live v2 deployment this re-check returned `CHANGED`:
   `deadline_or_launch` `December 1st` → `December 1, 2026` and
   `eligibility_summary` `NOT_STATED` → `Mint is open to everyone.`)
3. Failure cases:
   - `recheck_drop("99")` → reverts: "Drop not found".
   - `get_history_entry("99")` → reverts: "History entry not found".
   - If the page behind a record stops naming a project, the
     re-check reverts ("Re-check failed: the page no longer names a
     project") and the stored record and history are left untouched.

## v3 — complete snapshots + paginated history

Deploy `drop_check_v3.py` instead of `drop_check_v2.py` (same runner
header rule). Live v3 deployment used for the runs below:
`0xAF2dD62Ccc6C445CC6a3baB9D28526B88e3F386b`.

1. Complete Unicode snapshot: seed the Unicode test fixture page
   hosted in the app repo,
   `check_drop("https://adryanryan03-create.github.io/dropcheck-studio/terms-fixture.html")`,
   then `recheck_drop` that record. Expected: the history entry's
   `snapshot` is longer than 800 characters (the v2 truncation cap),
   parses as JSON, and every field equals the record returned by
   `get_drop` — including the Japanese project name, deadline and
   eligibility text, stored complete.
2. Pagination: after several re-checks, `get_history_total()`
   returns the global entry count. Walk the log with
   `get_history_page(offset, "2")` for offset 0, 2, 4, … — the pages
   together return every index 0..total−1 in order, and each paged
   entry matches `get_history_entry(index)`. Walk one record's
   history with `get_drop_history_page(drop_id, offset, "1")` the
   same way. There is no 200-entry reach cap: entries beyond the
   first 200 global records are reached by increasing `offset`
   (per-call page size is clamped to 100).
