# SocketGateway Standing Security Audit

Target: **SocketGateway** `0x3a23F943181408EAC424116Af7b7790c94Cb97a5` (Ethereum + 6 sibling chains).
Context: this contract was **drained ≈ $3.3M in January 2024**. This audit confirms *whether that specific path is actually closed today*, and whether any equivalent path is live.

## Read in this order
1. **`REPORT.md`** — open questions, verdict, the historical vulnerability, entry-point ledger, dependency/class scan, rebuttal register, off-chain/closing.
2. **`RESOLVED_SYSTEM.md`** — trust graph, live authority/config state, route/impl inventory, cross-chain table, data-artifact index.

## Layout
- `target/src/` — full verified source of the gateway (`SocketGateway`, 50 files).
- `recovered/` — the specific route/controller logic files analyzed, the disabled-route **sentinel** (source + runtime bytecode), and the **unverified** route 394–396 recovery (bytecode + extracted selectors).
- `graph/` — machine-readable evidence: route map, `NewRouteAdded` events, resolved impl names, the 447-id WrappedTokenSwapper **marker scan** result, and a live-state snapshot.
- `scripts/` — `rpc.py` (Etherscan V2), `pubrpc.py` (public RPC), `marker_scan.py`, `extract_sources.py`.

## One-line result
The 2024 drain route (`WrappedTokenSwapperImpl`, id 406) is **de-registered and dead** on all 7 chains assessed, no equivalent arbitrary-call sink exists in any enabled route/controller, and the gateway holds no funds. **No finding clears the unprivileged/live/cheap gate.** The one residual risk is that the **single-EOA owner** can re-add such a route.
