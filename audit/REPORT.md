# Security Audit — SocketGateway (`0x3a23F943181408EAC424116Af7b7790c94Cb97a5`)

**Chain:** Ethereum mainnet (plus 6 sibling deployments assessed cross-chain)
**Target as handed off:** `0x3a23…97a5`, owner `0xb0BBff…C1836`, "drained 2024 via an unverified route."
**Date of assessment:** 2026-08-21
**Method:** verified-source review + bytecode/selector recovery + live-state queries (Etherscan V2, public RPCs) across 7 chains.

---

## 0. Premise check (what the target actually is)

Confirmed from chain state, not from the description:

| Claim in hand-off | Verified? | Finding |
|---|---|---|
| Address is a contract | ✅ | 24,306-byte runtime at `0x3a23…97a5`. |
| Owner `0xb0BB…C1836` | ✅ | `owner()` returns exactly this on **all 7 chains**. Ownership history: `0xe8dd38…` (deploy, 2023-03-17) → `0x5fd7d0…` (2023-04-17) → `0xb0BBff…` (2024-12-16). |
| "Drained 2024 via an unverified route" | ✅ (corrected) | The drained route (**routeId 406, `WrappedTokenSwapperImpl`**) *is verified source*. What was "unverified" in spirit is that it was a **newly-added, unvetted route** (added 2024-01-13, drained 2024-01-16). The route contract itself is verified on Etherscan. |
| Etherscan shows `Proxy: 1, Implementation 0xcfee2171…` | ❌ **false positive** | The EIP-1967 implementation slot is **zero**; `0x3a23` is **not** a proxy. `0xcfee2171dc6c670ef1e0df832df0cf37c31705e9` is simply the address registered at **routeId 434** (`ZeroxV2SwapImpl`); Etherscan's heuristic latched onto it. The full SocketGateway logic lives directly at `0x3a23`. |

**What the system is.** SocketGateway is a stateless bridge/swap *aggregator*. It holds no user funds of its own (ERC20 balances: USDC/USDT/WETH/DAI = 0, WBTC = 1 sat, ETH = 221 wei). Users grant it ERC20 **approvals** so it can pull their tokens for a bridge/swap within a single transaction. It dispatches every user request by **`delegatecall` into a "route" or "controller" implementation** selected by a numeric id. **The only value at risk is the pool of live user approvals** — realizable only if the gateway can be made to call `transferFrom(victim, attacker, …)` on a victim-approved token.

---

## 1. Open questions (ranked by what they'd cost if wrong)

1. **Owner is a single EOA, not a multisig.** `0xb0BBff…C1836` has no code (`eth_getCode` → `0x`). It holds `addRoute`, `disableRoute`, `setApprovalForRouters`, `rescueFunds` on every chain. A single key can **re-introduce a `WrappedTokenSwapper`-style route** at a new id and re-open the exact 2024 drain against the live approval pool. This is the dominant residual risk. It is **privileged** (outside the reachability gate → not a "finding"), but if that key is compromised the ceiling is the entire live-approval pool at that instant (the 2024 incident realized ≈ $3.3M this way). *Settle by:* moving ownership to a timelocked multisig; confirm the EOA is not a hot key.
2. **Chains not individually route-enumerated.** I verified 7 deployments (ETH, Polygon, Arbitrum, Optimism, Base, Avalanche, BSC). Socket also runs at the same address on Linea, Scroll, Gnosis, Mantle, Blast, zkSync Era, Aurora, Fantom and others. All 7 assessed share one owner and one disabled-route sentinel and show a coordinated 2024-01-16 disable, so the pattern is strong — but the un-enumerated chains are **not** proven free of a live `WrappedTokenSwapper`. *Settle by:* run the marker scan (below) against each remaining chain's route table.
3. **Route 394–396 (`0x92416cea…`) is unverified source.** Recovered by selector extraction + behavioral matching to be a `NativeOptimism` bridge variant (see §3). Its user-controlled `customBridgeAddress` is *not* a drain vector (typed deposit calls, never `transferFrom`), but the source is not on Etherscan. *Settle by:* verify the source or decompile fully; low expected impact.

None of these is an exploitable, unprivileged, live path. They are named here, above the verdict, deliberately.

---

## 2. Verdict

**No finding clears the reachability gate (unprivileged + live + cheap). The system is not currently drainable by an outside attacker.**

The January 2024 drain vector — **routeId 406 `WrappedTokenSwapperImpl`**, an arbitrary `fromToken.call(swapExtraData)` executed in the gateway's `delegatecall` context — is **closed**:

- `routes[406]` now resolves to the disabled sentinel `0x0f34a5…54f1`, whose `fallback()` reverts `RouteDisabled()`. Every path to route 406 (`executeRoute`, the `fallback` dispatch, and nested `swapAndBridge(swapId=406)`) hits the sentinel and reverts.
- There is **no re-enable function**; `disableRoute` only writes storage and only affects ids ≥ 385. A disabled id is permanently dead (a new impl can only be added at a *new* id via owner-only `addRoute`).
- A **full-range marker scan of all 447 routeIds on mainnet** (matching the byte-string `"Invalid wrapper contract"` unique to `WrappedTokenSwapperImpl`) found **0 enabled** occurrences; the only sentinel-disabled routes are 386, 406, 428, 431.
- The same de-registration is confirmed on **Polygon (route 404), Arbitrum (route 403), Optimism, Base, Avalanche, BSC** — no live `WrappedTokenSwapper` on any of the 7 chains.

Beyond that specific route, the whole unprivileged surface was checked for the same *class* (see §4–§5): every other route/controller either calls a **hardcoded** protocol address, makes a **typed** call to a user address that cannot reach `transferFrom`, or `delegatecall`s another *enabled* (non-vulnerable) route; and **every `transferFrom`/`safeTransferFrom` in the codebase uses `from = msg.sender`**. No second arbitrary-call-to-user-target sink exists in any enabled code.

Confidence: **high** for the 7 assessed chains; the residual uncertainty is operational (owner key) and the un-enumerated chains, both listed in §1.

---

## 3. The historical vulnerability (confirmed, now closed)

**Route 406 — `WrappedTokenSwapperImpl` (`0xcc5fda5e3ca925bd0bb428c8b2669496ee43067e`)**, added 2024-01-13, disabled 2024-01-16 19:25:47 UTC.

`src/swap/wrappedTokenSwapper/swapWrappedImpl.sol`:
```solidity
function performAction(address fromToken, address toToken, uint256 amount,
                       address receiverAddress, bytes32 metadata, bytes calldata swapExtraData) … {
  if (fromToken == NATIVE_TOKEN_ADDRESS) {
      … (bool success,) = toToken.call{value: amount}(swapExtraData);   // target+data attacker-controlled
  } else {
      ERC20(fromToken).safeTransferFrom(msg.sender, socketGateway, amount);  // pulls attacker's own token; amount can be 0
      (bool success,) = fromToken.call(swapExtraData);                  // target+data attacker-controlled  <<<
      …
      require((_finalBalanceTokenOut - _initialBalanceTokenOut) == amount, "Invalid wrapper contract");  // 0==0 when amount=0
      payable(receiverAddress).transfer(amount);
  }
}
```
`performActionWithIn` is identical.

**Invariant broken:** *the gateway must never call an attacker-chosen target with attacker-chosen calldata* (because it runs in `delegatecall` context, so `address(this)` = SocketGateway and the gateway's standing user approvals are usable).

**Exploit (the 2024 drain):**
1. `executeRoute(406, performAction(fromToken = USDC, toToken = 0, amount = 0, receiver = attacker, metadata = 0, swapExtraData = abi.encodeWithSelector(0x23b872dd /*transferFrom*/, victim, attacker, victimBalance)))`.
2. `safeTransferFrom(msg.sender, gateway, 0)` — moves 0, succeeds.
3. `USDC.call(transferFrom(victim, attacker, victimBalance))` — executed by the gateway (`msg.sender` to USDC = gateway); victim approved the gateway ⇒ tokens move victim → attacker.
4. Balance-delta `require` is `0 == 0`; `transfer(0)`; done. Repeat per victim/token. ≈ $3.3M realized.

**Why it's closed now (each link cited):**
- `routes[406]` = `0x0f34a5…54f1`. The sentinel (`DisabledSocketRoute`, recovered from bytecode) has `fallback(){ revert RouteDisabled(); }` and only owner-gated `rescueFunds/rescueEther` selectors — a `delegatecall` of `performAction` hits the fallback and reverts.
- The impl `0xcc5f` still exists on-chain **with the bug intact**, but is **inert**: it holds 0 funds and no one approves it directly (approvals go to the gateway); it is dangerous only when `delegatecall`ed by the gateway, which no enabled id does.
- Marker scan: 0 enabled `WrappedTokenSwapper` across all 447 ids on mainnet, and none on the other 6 chains.

This matches the discipline the brief demands: the "fix" was *de-registration*, not a code change — and I confirmed the de-registration is what's actually in the live route table today, on every chain assessed, rather than trusting the post-mortem.

---

## 4. Entry-point ledger

Selector set extracted mechanically from the deployed dispatcher (`DUP1 PUSH4 … EQ` pattern): **26 selectors**, all accounted for below, **plus `fallback()`** which treats any 4-byte `msg.sig` as a routeId.

### Unprivileged, value-touching (deep-analyzed)
| Selector | Function | Guard / why not exploitable |
|---|---|---|
| `0x1028c2bd` | `executeRoute(uint32,bytes)` | `delegatecall` to `addressAt(id)`. Safe ⟺ every reachable route is safe (§3, §5). Disabled ids → sentinel → revert. |
| `0xc3540448` | `executeRoutes(uint32[],bytes[])` | batch of the above; same. |
| `0x37c6145a` | `executeController((uint32,bytes))` | `delegatecall` to `controllers[id]`; all 3 controllers safe (§5). |
| `0x5dbd8f6b` | `executeControllers((uint32,bytes)[])` | batch of the above. |
| `0x96f4130c` | `swapAndMultiBridge((…))` | **non-functional**: first loop lacks `++index` → infinite loop → always reverts. Self-DoS, no fund path. |
| `fallback()` | any `msg.sig` → route id | funnels to `addressAt(uint32(msg.sig)).delegatecall`. Same route menu as `executeRoute`; adds no new sink. |

### Owner / nominee-gated (one-line disposition — do not clear the gate)
`addRoute(address)` `0x8c95ff1e`, `disableRoute(uint32)` `0x9e0bbd9f`, `addController(address)` `0xa7fc7a07`, `disableController(uint32)` `0x734427c8`, `setApprovalForRouters(address[],address[],bool)` `0x82230446`, `rescueFunds(address,address,uint256)` `0x6ccae054`, `rescueEther(address,uint256)` `0xe42e0ea9`, `nominateOwner(address)` `0x5b94db27` (onlyOwner), `claimOwner()` `0x3bd1adec` (onlyNominee).

### Views (one-line disposition)
`owner` `0x8da5cb5b`, `nominee` `0x20f99c0a`, `routes` `0x263af8e8`, `controllers` `0x90ea7413`, `routesCount` `0xfd326921`, `controllerCount` `0x15b9a8b8`, `getRoute` `0x7095d471`, `getController` `0xa67f534d`, `addressAt` `0x915ad7e9`, `disabledRouteAddress` `0x42cf3527`, `BRIDGE_AFTER_SWAP_SELECTOR` `0x52283e35`, `CENT_PERCENT` `0xa69685b5`.

**Row count 26 = selector count 26.** No wildcards. The implicit surface (fallback → arbitrary routeId) is enumerated by the route ledger in §3/§5.

### Exits (where value can leave the gateway)
The gateway holds ~0, so "exits" = what a `delegatecall`ed route can do with the gateway's context (its ~0 balance + its live user approvals):
1. **A route pulls `transferFrom(from,…)`** — every instance uses `from = msg.sender` (attacker's own tokens). Verified across the full impl set.
2. **A route calls an external target** — hardcoded aggregator/bridge (safe), or user-address *typed* deposit call (NativeOptimism; cannot reach `transferFrom`), or the (disabled) arbitrary WrappedTokenSwapper call.
3. **`rescueFunds` / `rescueEther`** — onlyOwner.
4. **`setApprovalForRouters`** — onlyOwner; grants gateway→route approvals (gateway holds ~0, so low value).

---

## 5. Dependency / composition map & the class scan

The gateway carries **no economic state** (no reserves, prices, shares, oracle, accumulators). There is nothing to manipulate across functions — the only cross-function edge is the shared `routes`/`controllers` mapping (writer: owner-only `addRoute`/`disableRoute`; readers: every `execute*` + `fallback`). Because the writer is privileged, no unprivileged composition can repoint a route mid-transaction. So the audit reduces to a **class question**: *does any reachable code let the gateway call an attacker-chosen target with attacker-chosen data, or `transferFrom` a `from` ≠ `msg.sender`?*

Exhaustive sink scan across the full impl superset (targets `0xcc5f`/`0xe72e`/`0xceb5`/`0x12a9` trees = 70–80 files each, plus the 7 newest impls):

| Sink pattern | Where | Target | Verdict |
|---|---|---|---|
| `fromToken.call(swapExtraData)` | `WrappedTokenSwapperImpl` (406) | **user** | the 2024 bug — **DISABLED** |
| `ONEINCH_AGGREGATOR.call` | `OneInchImpl` | hardcoded | safe |
| `zeroXExchangeProxy.call` / `zeroXAllowanceHolder.call` | `ZeroXSwapImpl` / `ZeroxV2SwapImpl` | hardcoded | safe |
| `rainbowSwapAggregator.call` | `RainbowSwapImpl` | hardcoded | safe |
| `SWAP_PROVIDER_CONTRACT.call` | `SocketSwapImpl` (432) | hardcoded | safe |
| `kyberswapRouter.call` | `KyberSwapImpl` (441) | hardcoded | safe |
| `mayanForwarderContract.forwardERC20/Eth` + `safeApprove(forwarder,MAX)` | `MayanBridgeImpl` (437/443) | hardcoded forwarder | safe (user `mayanProtocolAddress` handled inside Mayan; gateway approves only the hardcoded forwarder, for the attacker's own deposited amount) |
| `L1StandardBridge(customBridgeAddress).depositERC20To/…` + `safeApprove(customBridgeAddress,MAX)` | `NativeOptimism*` (394–396, 404-family, …) | **user** but **typed** | safe (deposit-selector calls only, never `transferFrom`; approve is on the gateway's empty balance) |
| `feesTakerAddress.call{value}("")` | `FeesTakerController` (1/2) | user, **empty data** | safe (sends only gateway ETH ≈ 0; ERC20 branch pulls `from = msg.sender`) |
| `tx.origin.call{value}("")` / `msg.sender.call{value}("")` | `StargateV2` refund | caller, empty data | safe (refund of caller's own excess) |
| `toAddress.call{gas}(…)` | `receivers/stargate-receiver.sol` | user | **out of scope of the gateway** — receiver is a separate destination-chain contract, not a registered route; noted as a distinct target (holds transient bridge funds; not assessed for its own holdings). |
| `getRoute(swapId).delegatecall(swapData)` | every `swapAndBridge` + controllers | enabled route | safe (reaches only enabled routes; disabled → sentinel → revert) |

`transferFrom`/`safeTransferFrom` audit: **every** call site uses `from = msg.sender` (including the calldata-packed gas-optimized variants `ERC20(address(bytes20(msg.data[…]))).safeTransferFrom(msg.sender, …)`). No route pulls from a user-supplied `from`.

**Controllers (3):** `RefuelSwapAndBridgeController` and two `FeesTakerController` deployments — all compose `_executeRoute` (nested route dispatch) and/or `from = msg.sender` transfers. No arbitrary-call sink.

---

## 6. Rebuttal register (candidates killed, with the citation)

| Candidate | Why it dies |
|---|---|
| Route 406 arbitrary call still exploitable | `routes[406]` = sentinel; sentinel `fallback` reverts `RouteDisabled()`; no re-enable fn. Marker scan: 0 enabled wrapper. |
| `CctpImpl` (386 disabled / **407 active**) is the bug | `Cctp.sol` uses hardcoded `tokenMessenger`; `.transfer` moves gateway's own (0) balance. 386's disable was precautionary; 407 safe. |
| `SocketSwapImpl` (431 disabled / **432 active**) is the bug | `SocketSwapImpl.sol` calls **hardcoded** `SWAP_PROVIDER_CONTRACT`. 431 was a duplicate-registration cleanup. |
| Unverified route 394–396 (`0x92416cea`) hides a sink | Recovered as `NativeOptimism` variant (selectors: `NATIVE_OPTIMISM_*`, `bridgeERC20To`, `swapAndBridge`…); customBridgeAddress reaches only typed deposit selectors, never `transferFrom`. Holds 0. |
| NativeOptimism `customBridgeAddress` + `safeApprove(MAX)` drains victims | approve is on the gateway's **own** balance (≈0); no victim approval is reachable; calls are typed. |
| Aggregator swaps (`1inch/0x/Kyber/Rainbow`) let arbitrary data drain | target is a **hardcoded** trusted aggregator operating on `msg.sender`-supplied funds; gateway holds nothing for it to pull. |
| `swapAndBridge(swapId)` nested delegatecall reaches the bug | `getRoute(swapId)` → sentinel for 406 → revert; reaches only enabled (safe) routes. |
| Direct call to impl `0xcc5f` | runs in `0xcc5f`'s own context, which holds no approvals/funds → nothing to steal. |
| `swapAndMultiBridge` reachable value bug | function always reverts (missing `++index`); no state reached. |
| Read-only / cross-function reentrancy | gateway has no priced state; nothing to read stale. |

---

## 7. Off-chain trust & closing

- **Off-chain components:** none are load-bearing for *this* gateway's safety. It is a synchronous router; it does not consume oracles, attestations, or a validator set. Bridge *destinations* (Stargate, Across, Hop, CCTP, Mayan, Optimism/Arbitrum native bridges, …) carry their own trust, but a failure there does not let an outsider drain approvals held by *this* contract — it affects delivery on the far side, outside this scope.
- **What I could not read:** Optimism/Base/BSC/Avalanche are not served by the Etherscan V2 free key; I routed around it with public RPCs and completed the route/marker scan for each (BSC via `bsc-dataseed1.bnbchain.org` after one endpoint 502'd). Chains beyond the 7 (Linea, Scroll, Gnosis, Mantle, Blast, zkSync, Aurora, Fantom) are **unassessed** — named in §1.
- **Assumptions and how they cut:** (a) Etherscan's verification of `0x3a23` faithfully reflects the deployed bytecode — standard, and corroborated by my independent selector extraction. (b) The `"Invalid wrapper contract"` byte-string is a sound cross-chain fingerprint for `WrappedTokenSwapperImpl` — it is a `require` reason unique to that contract; a compiler could in principle split it, so a *negative* marker hit on an enabled route was always cross-checked against the route's contract name where source was available (mainnet 385–446). (c) The owner EOA key is honest — if false, §1.1 is the whole ballgame.

**Bottom line.** The contract handed off was drained in January 2024 through routeId 406's arbitrary-call `WrappedTokenSwapperImpl`. That exact path is de-registered and dead on all seven deployments I could read, no equivalent sink exists in any enabled route or controller, and the gateway holds no funds of its own. The only way back to the 2024 outcome runs through the **single-EOA owner** re-adding a malicious route — a privileged action, and the one thing worth hardening.
