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
