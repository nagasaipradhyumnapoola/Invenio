"""Run the rediscovery test from the command line.

    python scripts/rediscovery.py                 # every case
    python scripts/rediscovery.py neural-networks # selected cases

Uses GEMINI_API_KEY or OPENAI_API_KEY only when ALLOW_SERVER_LLM_KEYS=true.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.cross_domain.rediscovery import CASES, get_case, run_case  # noqa: E402


async def main(ids: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cases = [get_case(i) for i in ids] if ids else CASES
    if None in cases:
        print("Unknown case. Choose from:", ", ".join(c.id for c in CASES))
        return 2
    slots = asyncio.Semaphore(2)  # stay within the free APIs' limits

    async def run(case):
        async with slots:
            return await run_case(case)

    results = await asyncio.gather(*(run(c) for c in cases))
    for case, r in zip(cases, results):
        print(f"{'PASS' if r.passed else 'FAIL'}  {case.topic} (up to {case.cutoff_year}) -> {case.breakthrough}")
        print(f"      rank {r.rank or 'not found'}; top 5: {', '.join(r.top_fields) or 'nothing'}")
        for paper in r.evidence[:3]:
            print(f"      {paper.year}: {paper.title[:90]}")
        print(f"      chance of passing at random: {r.chance_of_passing_randomly:.0%}; future wording: {r.future_terms or 'none'}")
    print(f"\n{sum(r.passed for r in results)} of {len(cases)} passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main(sys.argv[1:])))
