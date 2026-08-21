# Resolved System — SocketGateway

## Target
- **SocketGateway** `0x3a23F943181408EAC424116Af7b7790c94Cb97a5` (Ethereum), verified source `SocketGateway`, solc 0.8.7, optimizer 1,000,000 runs.
- **Not a proxy** (EIP-1967 impl slot = 0). Full logic at the address. Source recovered → `audit/target/src/` (50 files).

## Architecture (how power & value move)
- User calls `executeRoute(routeId, data)` (or `executeRoutes`, `executeController(s)`, `swapAndMultiBridge`, or hits `fallback()` with `msg.sig = routeId`).
- Dispatch: `addressAt(routeId).delegatecall(data)`.
  - `routeId < 385` → **hardcoded jump table** baked into bytecode (immutables). *Cannot be changed or disabled* except by redeploying the whole contract.
  - `routeId ≥ 385` → **`routes[routeId]` storage mapping** (set by `addRoute`, sentinel by `disableRoute`).
- `delegatecall` ⇒ route code runs with `address(this) = gateway`, so routes can spend the gateway's balance **and its standing user approvals**.
- Value model: gateway holds ~0; value at risk = live user approvals. Drainable only if the gateway is made to `transferFrom(victim, …)` a victim-approved token.

## Live authority & config state (queried 2026-08-21)
| Field | Value |
|---|---|
| `owner()` | `0xb0BBff6311b7F245761A7846d3Ce7B1b100C1836` — **EOA** (no code) |
| ownership history | `0xe8dd38…` (2023-03-17) → `0x5fd7d0…` (2023-04-17) → `0xb0BBff…` (2024-12-16) |
| `routesCount()` | 447 (ids 0–446; 0–384 hardcoded, 385–446 storage) |
| `controllerCount()` | 3 |
| `disabledRouteAddress()` | `0x0f34a522ff82151c90679b73211955068fd854f1` (sentinel; `fallback` reverts `RouteDisabled()`) |
| gateway ERC20 balances | USDC/USDT/WETH/DAI = 0, WBTC = 1 sat, ETH = 221 wei |
| disabled routes | 386, 406, 428, 431 (via `RouteDisabled` events) |

## The value-path contracts (all read as source or recovered)
| routeId(s) | Address | Contract | Notes |
|---|---|---|---|
| 406 (disabled) | `0xcc5fda5e…43067e` | `WrappedTokenSwapperImpl` | **the 2024 drain** — arbitrary `fromToken.call`. Now sentinel. Impl still on-chain, inert (0 funds). |
| 386 (disabled)/407 | `0xe72edec2…fa52c` | `CctpImpl` | hardcoded `tokenMessenger`; safe. 386 disabled precautionarily; 407 same code, safe. |
| 431 (disabled)/432 | `0xceb596cb…7979` | `SocketSwapImpl` | hardcoded `SWAP_PROVIDER_CONTRACT`; safe. 431 = dup cleanup. |
| 428 (disabled) | `0x12a9289e…964c` | `AcrossClaimImpl` | disabled 2024-06-19. |
| 394–396 | `0x92416cea…d594` | **unverified** — recovered as `NativeOptimism` variant | typed deposit calls; not a drain vector. Selectors → `audit/recovered/unverified_route_394_396/selectors.json`. |
| 385–446 (full) | — | see `audit/graph/route_impl_names_385_446.json` | 57 unique impls; names resolved; no enabled `WrappedTokenSwapper`. |
| sentinel | `0x0f34a522…54f1` | `DisabledSocketRoute` (unverified; recovered from bytecode) | `fallback(){revert RouteDisabled()}` + owner-only rescue. |

Recovered key logic files (curated) → `audit/recovered/`: `406_WrappedTokenSwapperImpl__swapWrappedImpl.sol`, `386_407_CctpImpl__Cctp.sol`, `431_432_SocketSwapImpl.sol`, `DisabledSocketRoute__sentinel_source.sol` (+ `__sentinel_runtime.hex`), `NativeOptimism.sol`, `437_MayanBridge.sol`, `441_KyberSwapImpl.sol`, `434_ZeroxV2SwapImpl.sol`, `FeesTakerController.sol`, `BaseController.sol`, `RefuelSwapAndBridgeController.sol`, `stargate-receiver__separate-not-a-route.sol`, and `unverified_route_394_396/` (bytecode + selectors). Full canonical gateway source: `audit/target/src/`.

## Cross-chain (weakest deployment governs) — 7 deployments assessed
Same address `0x3a23…97a5`, same owner `0xb0BBff…`, same sentinel `0x0f34a5…` on every chain.

| Chain | owner=b0bb | routesCount | WrappedTokenSwapper status |
|---|---|---|---|
| Ethereum (1) | ✅ | 447 | route 406 → sentinel; **0 enabled** (447-id marker scan) |
| Polygon (137) | ✅ | 433 | route 404 was `WrappedTokenSwapperImpl` → sentinel |
| Arbitrum (42161) | ✅ | 432 | route 403 was `WrappedTokenSwapperImpl` → sentinel |
| Optimism (10) | ✅ | 428 | storage-route marker scan: **0 enabled** |
| Base (8453) | ✅ | 428 | storage-route marker scan: **0 enabled** |
| Avalanche (43114) | ✅ | 412 | storage-route marker scan: **0 enabled** |
| BSC (56) | ✅ | 417 | storage-route marker scan: **0 enabled** |

All show a coordinated **2024-01-16** route disable (ETH 386/406, Polygon 404, Arbitrum 403).

**Unassessed:** Linea, Scroll, Gnosis, Mantle, Blast, zkSync Era, Aurora, Fantom (same architecture/owner expected; not route-enumerated).

## Data artifacts
- `audit/graph/routes_385_446.json` — current stored addr per storage route.
- `audit/graph/newrouteadded.json` — `NewRouteAdded` events (id → original addr, block, time).
- `audit/graph/route_impl_names_385_446.json` — resolved contract names.
- `audit/graph/mainnet_marker_scan.json` — 447-id WrappedTokenSwapper marker scan result (`wrapper_hits: []`).
- `audit/scripts/` — `rpc.py`, `pubrpc.py`, `marker_scan.py`, `extract_sources.py`.
