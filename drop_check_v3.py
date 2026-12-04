# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import json
from dataclasses import dataclass
from genlayer import *


@allow_storage
@dataclass
class Drop:
    submitter: str
    url: str
    project_name: str
    chain: str
    deadline_or_launch: str
    cost_model: str
    eligibility_summary: str
    checks: u256
    last_status: str


@allow_storage
@dataclass
class TermCheck:
    drop_id: str
    check_no: u256
    status: str
    changed_fields: str
    snapshot: str


class DropCheck(gl.Contract):
    """
    DropCheck v2 — consensus-verified snapshots of airdrop / project
    terms taken from public project pages, now with re-verification
    and change detection.

    Anyone can submit the URL of a project or airdrop page
    (check_drop). The leader renders the page and uses an LLM to
    extract a small structured record: the project name, the chain it
    runs on, its deadline or launch timing, its cost model (free /
    paid / unclear), and a short eligibility summary. Every validator
    independently repeats the render and the extraction, and the
    record is only accepted when the extracted JSON matches exactly
    under the strict equivalence principle. The extraction is
    deliberately limited to short, page-verbatim style values so that
    two honest extractions of the same page are identical, while a
    hallucinated or manipulated record diverges and fails consensus.

    NEW IN V2 (the v1.1 milestone): a stored drop can be re-checked
    at any time with recheck_drop. The contract re-runs the exact
    same consensus extraction on the drop's URL and compares the five
    term fields against the stored snapshot. Every re-check is
    appended to a public verification history (history) with a status
    of UNCHANGED or CHANGED, the list of fields that changed, and the
    full new terms snapshot. When the terms changed, the stored
    record is updated in place (keeping the original submitter and
    URL), so the registry shows both the current consensus-verified
    terms and an auditable trail of how they evolved. Project pages
    quietly move deadlines, switch chains or turn a "free" mint into
    a paid one — DropCheck v2 makes those edits visible.

    V3 (reviewer-fix release, 2026-12-05) addresses two points raised
    in Portal review of the v1.1 milestone:

    1. COMPLETE SNAPSHOTS. v2 stored each re-check snapshot as
       json.dumps(terms)[:800] — a hard 800-character cut. Because
       JSON serialization escapes every non-ASCII character to a
       \\uXXXX sequence (6 chars, 12 for astral characters), a
       Unicode-heavy terms record serializes to well over 800 chars
       and the snapshot was truncated mid-string, leaving invalid,
       incomplete JSON. v3 stores the COMPLETE serialized normalized
       terms — no truncation anywhere in the snapshot path — so the
       snapshot always parses back to exactly the terms that were
       compared, Unicode values included.
    2. PAGINATED HISTORY. v2 exposed the global history log only one
       entry at a time, and the DropCheck Studio history view scanned
       it with a hard-coded cap of 200 entries, so re-checks beyond
       the first 200 global records were unreachable. v3 adds
       get_history_total, get_history_page(offset, limit) and
       get_drop_history_page(drop_id, offset, limit) — offset/limit
       pagination over the global log and over each drop's own
       entries (backed by a per-drop index list maintained on every
       re-check) — so every history entry is reachable, with no cap.
       The v2 views (get_history_count, get_history_entry) are kept
       unchanged for backward compatibility.
    """

    drops: TreeMap[str, Drop]
    drop_count: u256
    history: TreeMap[str, TermCheck]
    history_count: u256
    history_counts: TreeMap[str, u256]
    # v3: per-drop list of global history indices (comma-joined), so a
    # drop's history can be paged directly instead of scanning the
    # whole global log.
    history_index_lists: TreeMap[str, str]

    # The five consensus-extracted term fields, in comparison order.
    TERM_FIELDS = (
        "project_name",
        "chain",
        "deadline_or_launch",
        "cost_model",
        "eligibility_summary",
    )

    def __init__(self):
        self.drop_count = u256(0)
        self.history_count = u256(0)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _validate_url(self, url: str) -> str:
        cleaned = url.strip()
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            raise Exception("URL must start with http:// or https://")
        if len(cleaned) > 512:
            raise Exception("URL must be at most 512 characters")
        return cleaned

    def _fetch_page_text(self, url: str) -> str:
        # Runs inside the non-deterministic block: the leader renders
        # the page, and each validator renders it again independently.
        return str(gl.nondet.web.render(url, mode="text"))[:6000]

    def _extract_terms(self, url: str) -> dict:
        def run_extraction() -> str:
            page_text = self._fetch_page_text(url)
            task = f"""
Extract the airdrop / project terms from the web page content below.
Use ONLY information stated on the page; never guess.

Web page content:
{page_text}

Respond in JSON:
{{
    "project_name": str // the project's name, exactly as written on
                        // the page (short). If the page does not name
                        // a project, use exactly "NOT_FOUND".
    "chain": str // the blockchain the project runs on, exactly as
                 // stated on the page (e.g. "Ethereum", "Base",
                 // "Robinhood Chain"). If not stated, use exactly
                 // "NOT_STATED".
    "deadline_or_launch": str // the mint / claim / launch date or
                              // deadline exactly as stated on the
                              // page (short). If not stated, use
                              // exactly "NOT_STATED".
    "cost_model": str // exactly one of: "free" (joining/minting
                      // costs nothing but network gas), "paid" (a
                      // price, purchase, deposit or spend is
                      // required), or "unclear" (the page does not
                      // state the cost clearly).
    "eligibility_summary": str // ONE short sentence (max 120 chars)
                               // summarising who can take part (e.g.
                               // whitelist, waitlist, open to all),
                               // based only on the page. If the page
                               // says nothing about eligibility, use
                               // exactly "NOT_STATED".
}}
It is mandatory that you respond only using the JSON format above,
nothing else. Your output must be only JSON without any formatting
prefix or suffix, perfectly parsable by a JSON parser.
            """
            result = gl.nondet.exec_prompt(task).replace("```json", "").replace("```", "")
            return json.dumps(json.loads(result), sort_keys=True)

        verdict = json.loads(gl.eq_principle.strict_eq(run_extraction))
        return verdict

    def _normalize_terms(self, terms: dict) -> dict:
        # Applies exactly the same defaults / validation / truncation
        # that check_drop has always applied before storing a record,
        # so a re-check compares like with like.
        project_name = str(terms.get("project_name", "NOT_FOUND")).strip()
        chain = str(terms.get("chain", "NOT_STATED")).strip() or "NOT_STATED"
        deadline_or_launch = (
            str(terms.get("deadline_or_launch", "NOT_STATED")).strip() or "NOT_STATED"
        )
        cost_model = str(terms.get("cost_model", "unclear")).strip().lower()
        if cost_model not in ("free", "paid", "unclear"):
            cost_model = "unclear"
        eligibility_summary = (
            str(terms.get("eligibility_summary", "NOT_STATED")).strip() or "NOT_STATED"
        )
        return {
            "project_name": project_name[:120],
            "chain": chain[:80],
            "deadline_or_launch": deadline_or_launch[:120],
            "cost_model": cost_model,
            "eligibility_summary": eligibility_summary[:200],
        }

    # ------------------------------------------------------------------
    # Public write methods
    # ------------------------------------------------------------------

    @gl.public.write
    def check_drop(self, url: str) -> None:
        clean_url = self._validate_url(url)

        terms = self._normalize_terms(self._extract_terms(clean_url))

        if terms["project_name"] == "NOT_FOUND" or len(terms["project_name"]) == 0:
            raise Exception("The page does not name a project")

        drop_id = str(int(self.drop_count))
        self.drops[drop_id] = Drop(
            submitter=str(gl.message.sender_address),
            url=clean_url,
            project_name=terms["project_name"],
            chain=terms["chain"],
            deadline_or_launch=terms["deadline_or_launch"],
            cost_model=terms["cost_model"],
            eligibility_summary=terms["eligibility_summary"],
            checks=u256(1),
            last_status="VERIFIED",
        )
        self.drop_count = u256(int(self.drop_count) + 1)

    @gl.public.write
    def recheck_drop(self, drop_id: str) -> None:
        if drop_id not in self.drops:
            raise Exception("Drop not found")
        drop = self.drops[drop_id]

        # Re-run the exact same consensus extraction on the stored URL.
        terms = self._normalize_terms(self._extract_terms(drop.url))

        # Never record garbage: if the page no longer names a project,
        # fail the whole re-check instead of overwriting the record.
        if terms["project_name"] == "NOT_FOUND" or len(terms["project_name"]) == 0:
            raise Exception("Re-check failed: the page no longer names a project")

        stored = {
            "project_name": drop.project_name,
            "chain": drop.chain,
            "deadline_or_launch": drop.deadline_or_launch,
            "cost_model": drop.cost_model,
            "eligibility_summary": drop.eligibility_summary,
        }
        changed = [f for f in self.TERM_FIELDS if terms[f] != stored[f]]
        status = "CHANGED" if changed else "UNCHANGED"
        changed_fields = ",".join(changed)
        # v3 FIX (review point 1): store the COMPLETE serialized
        # normalized terms. v2 truncated this string to 800 chars,
        # which cut Unicode-heavy snapshots mid-escape (each
        # non-ASCII char serializes to a 6/12-char \\uXXXX sequence),
        # leaving invalid, incomplete JSON. No truncation here: the
        # stored snapshot always parses back to exactly `terms`.
        snapshot = json.dumps(terms, sort_keys=True)

        check_no = u256(int(drop.checks) + 1)

        history_index = str(int(self.history_count))
        self.history[history_index] = TermCheck(
            drop_id=drop_id,
            check_no=check_no,
            status=status,
            changed_fields=changed_fields,
            snapshot=snapshot,
        )
        self.history_count = u256(int(self.history_count) + 1)
        if drop_id in self.history_counts:
            self.history_counts[drop_id] = u256(int(self.history_counts[drop_id]) + 1)
        else:
            self.history_counts[drop_id] = u256(1)
        # v3: append this entry's global index to the drop's own
        # index list, backing get_drop_history_page.
        if drop_id in self.history_index_lists and self.history_index_lists[drop_id]:
            self.history_index_lists[drop_id] = (
                self.history_index_lists[drop_id] + "," + history_index
            )
        else:
            self.history_index_lists[drop_id] = history_index

        drop.checks = check_no
        drop.last_status = status
        if changed:
            drop.project_name = terms["project_name"]
            drop.chain = terms["chain"]
            drop.deadline_or_launch = terms["deadline_or_launch"]
            drop.cost_model = terms["cost_model"]
            drop.eligibility_summary = terms["eligibility_summary"]
        self.drops[drop_id] = drop

    # ------------------------------------------------------------------
    # Public view methods
    # ------------------------------------------------------------------

    @gl.public.view
    def get_drop(self, drop_id: str) -> dict:
        if drop_id not in self.drops:
            raise Exception("Drop not found")
        drop = self.drops[drop_id]
        return {
            "submitter": drop.submitter,
            "url": drop.url,
            "project_name": drop.project_name,
            "chain": drop.chain,
            "deadline_or_launch": drop.deadline_or_launch,
            "cost_model": drop.cost_model,
            "eligibility_summary": drop.eligibility_summary,
            "checks": int(drop.checks),
            "last_status": drop.last_status,
        }

    @gl.public.view
    def get_drop_count(self) -> int:
        return int(self.drop_count)

    @gl.public.view
    def get_history_count(self, drop_id: str) -> int:
        if drop_id in self.history_counts:
            return int(self.history_counts[drop_id])
        return 0

    @gl.public.view
    def get_history_entry(self, index: str) -> dict:
        if index not in self.history:
            raise Exception("History entry not found")
        entry = self.history[index]
        return {
            "drop_id": entry.drop_id,
            "check_no": int(entry.check_no),
            "status": entry.status,
            "changed_fields": entry.changed_fields,
            "snapshot": entry.snapshot,
        }

    # ------------------------------------------------------------------
    # v3 paginated history views (review point 2)
    # ------------------------------------------------------------------

    def _parse_page(self, offset: str, limit: str) -> tuple:
        # Shared offset/limit parsing for the paginated views. The
        # page size is clamped to 1..100 per call — that is a page
        # size, not a reach cap: any entry is reachable by paging
        # with increasing offsets.
        try:
            off = int(offset)
            lim = int(limit)
        except Exception:
            raise Exception("offset and limit must be integers")
        if off < 0:
            raise Exception("offset must be >= 0")
        if lim < 1:
            lim = 1
        if lim > 100:
            lim = 100
        return off, lim

    def _history_entry_at(self, index: int) -> dict:
        entry = self.history[str(index)]
        return {
            "index": index,
            "drop_id": entry.drop_id,
            "check_no": int(entry.check_no),
            "status": entry.status,
            "changed_fields": entry.changed_fields,
            "snapshot": entry.snapshot,
        }

    @gl.public.view
    def get_history_total(self) -> int:
        # Total number of entries in the global history log.
        return int(self.history_count)

    @gl.public.view
    def get_history_page(self, offset: str, limit: str) -> dict:
        # One page of the GLOBAL history log, oldest first. Entries
        # beyond the first 200 global records — unreachable in the
        # v2 history view — are reached by paging with offset.
        off, lim = self._parse_page(offset, limit)
        total = int(self.history_count)
        entries = []
        end = min(off + lim, total)
        for i in range(off, end):
            entries.append(self._history_entry_at(i))
        return {
            "total": total,
            "offset": off,
            "limit": lim,
            "returned": len(entries),
            "entries": entries,
        }

    @gl.public.view
    def get_drop_history_page(self, drop_id: str, offset: str, limit: str) -> dict:
        # One page of a single drop's re-check history, oldest first,
        # read from the drop's own index list (no global scan).
        off, lim = self._parse_page(offset, limit)
        if drop_id in self.history_index_lists and self.history_index_lists[drop_id]:
            indices = self.history_index_lists[drop_id].split(",")
        else:
            indices = []
        total = len(indices)
        entries = []
        for j in range(off, min(off + lim, total)):
            entries.append(self._history_entry_at(int(indices[j])))
        return {
            "drop_id": drop_id,
            "total": total,
            "offset": off,
            "limit": lim,
            "returned": len(entries),
            "entries": entries,
        }
