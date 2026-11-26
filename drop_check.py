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


class DropCheck(gl.Contract):
    """
    DropCheck stores consensus-verified snapshots of airdrop / project
    terms taken from public project pages.

    Anyone can submit the URL of a project or airdrop page
    (check_drop). The leader renders the page and uses an LLM to extract
    a small structured record: the project name, the chain it runs on,
    its deadline or launch timing, its cost model (free / paid /
    unclear), and a short eligibility summary. Every validator
    independently repeats the render and the extraction, and the record
    is only accepted when the extracted JSON matches exactly under the
    strict equivalence principle. The extraction is deliberately limited
    to short, page-verbatim style values so that two honest extractions
    of the same page are identical, while a hallucinated or manipulated
    record diverges and fails consensus.

    The stored record is therefore not "someone said this drop is
    free" — it is "GenLayer consensus verified that this page stated
    these terms at the time of the call", which makes the contract a
    tamper-evident terms registry that agents and users can consult
    before spending time or money on a drop.
    """

    drops: TreeMap[str, Drop]
    drop_count: u256

    def __init__(self):
        self.drop_count = u256(0)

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

    # ------------------------------------------------------------------
    # Public write methods
    # ------------------------------------------------------------------

    @gl.public.write
    def check_drop(self, url: str) -> None:
        clean_url = self._validate_url(url)

        terms = self._extract_terms(clean_url)

        project_name = str(terms.get("project_name", "NOT_FOUND")).strip()
        if project_name == "NOT_FOUND" or len(project_name) == 0:
            raise Exception("The page does not name a project")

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

        drop_id = str(int(self.drop_count))
        self.drops[drop_id] = Drop(
            submitter=str(gl.message.sender_address),
            url=clean_url,
            project_name=project_name[:120],
            chain=chain[:80],
            deadline_or_launch=deadline_or_launch[:120],
            cost_model=cost_model,
            eligibility_summary=eligibility_summary[:200],
        )
        self.drop_count = u256(int(self.drop_count) + 1)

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
        }

    @gl.public.view
    def get_drop_count(self) -> int:
        return int(self.drop_count)
