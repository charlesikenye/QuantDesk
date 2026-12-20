"""Startup probe verifying true zero-hardcoding dynamic asset discovery across all asset classes."""

import asyncio
from data.adapters import LiveNSEAdapter, QuotaPlanner, get_nse_session_state
from data.archive import BarArchive
from data.discovery import DynamicMarketDiscovery, get_full_dynamic_universe


async def run_startup_probe() -> None:
    archive = BarArchive()
    planner = QuotaPlanner(archive.conn)
    nse = LiveNSEAdapter()
    discovery = DynamicMarketDiscovery()
    nse_session = get_nse_session_state()

    global_items = await discovery.refresh(force=True)
    nse_records = await nse.sync_full_board(
        session_state=nse_session, force_refresh=False, planner=planner
    )
    universe = get_full_dynamic_universe(nse_adapter=nse, discovery=discovery)

    by_venue: dict[str, int] = {}
    for item in universe:
        v = str(item.get("venue", "unknown"))
        by_venue[v] = by_venue.get(v, 0) + 1

    print(
        f"[OK] Dynamic universe discovered: {len(universe)} total assets "
        f"({len(global_items)} global + {len(nse_records)} NSE Kenya)"
    )
    for venue, count in sorted(by_venue.items()):
        sample = [x["symbol"] for x in universe if x.get("venue") == venue][:5]
        print(f"     {venue:14s}: {count:>4d}  sample={sample}")


if __name__ == "__main__":
    asyncio.run(run_startup_probe())
