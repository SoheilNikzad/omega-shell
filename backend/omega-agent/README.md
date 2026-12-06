# Omega Agent — read-only blockchain RPC adapter

This directory contains the deployed public chat adapter, bounded natural-language RPC router, non-EVM RPC adapter, central Tether registry and unit tests. The browser continues to use the Omega chat API at https://rpcnode.omegadn.ir/omega/chat. Frontend registry data is generated from token_registry.json and mirrored in shared/token-registry.js.

## Supported networks

- EVM-compatible eRPC routes: TRON, Ethereum, BNB Smart Chain, Polygon, Arbitrum One, Optimism, Avalanche C-Chain, plus the existing Tokenomist mainnet and testnet.
- Native routes: Solana, TON and Aptos via the restricted native_rpc.py adapter.
- Tether lookup is restricted to the registered asset variants, not arbitrary token symbols. The registry records contract/mint, decimals and variant (USDT, USDT0 or Binance-Peg BSC-USD).
- Multi-EVM lookup accepts one 20-byte EVM address, queries Ethereum, BSC, Polygon, Arbitrum, Optimism and Avalanche, and reports a nominal total only if all six succeed. TRON and non-EVM networks are excluded from this total. The total is not a market valuation.

## API

Existing EVM JSON-RPC paths: /main/evm/{chainId}. New chain IDs: 1, 42161, 10, 43114. Native paths: /main/native/{solana|ton|aptos}. Native methods: getNetworkStatus (no parameters), getBalance (one address), getTokenBalance (one address). The native adapter exposes a bounded, normalized JSON-RPC interface rather than a transparent upstream proxy.

The services are intended for a trusted host behind the existing reverse proxy. The router uses the local eRPC gateway and fixed chain/method allowlists; arbitrary RPC URLs and methods are not accepted. The ordinary chat path uses the restricted Hermes omega profile and the local model. No credentials, private profile configuration, state databases or deployment backups are included.

Native networks support balances and network status only. TON uses indexed data which may lag; Aptos token balances cover the primary fungible store only; Solana sums returned finalized SPL token accounts. Upstream failures are not zero balances. A receipt status is not a guarantee of finality. Complete wallet history, historical balances and tracing remain unsupported. The public upstreams can rate-limit or fail; local archival nodes are a separate project stage.

## Conversational routing and public web tools

The chat adapter reuses recent user-supplied wallet context for follow-up queries. Explicit RPC requests retain the existing deterministic method and chain allowlists. Ambiguous wallet phrasing may be classified by the local Qwen model into a constrained operation; the model cannot supply an RPC URL, arbitrary method or fabricated address. The browser sends up to ten recent messages; no long-term server-side conversation database is introduced.

Public keyword search uses Brave Search. Set BRAVE_SEARCH_API_KEY in the service environment for the official API. Without a key, a best-effort public result parser is used; it can fail or change and must not be treated as a guaranteed service. Direct page reading is restricted to an explicit list of HTTPS documentation/Wikipedia domains, with redirects and query strings disabled. Search queries are sent to the search provider, not the conversation history; known wallet identifiers and common sensitive patterns are blocked from search. Pattern filtering is not a guarantee of anonymity. The model summarizes retrieved text without access to execution tools and responses include source links. External excerpts are untrusted and may be incomplete. Never provide private data in search queries.

## Tests

Run the offline unit tests (Python 3.10+):
```sh
cd backend/omega-agent
PYTHONDONTWRITEBYTECODE=1 python3 test_blockchain_tools.py
PYTHONDONTWRITEBYTECODE=1 python3 test_intent_web.py
```

The existing scripts/test-shell-locales.mjs browser test covers the new Pi network selection and mocked token lookups along with locale persistence and responsive layout. Live upstream validation was performed separately through the public gateway. Tests do not sign or submit financial transactions.

## Deployment

Deploy app.py, blockchain_tools.py, intent_router.py, web_tools.py and token_registry.json together to the existing public chat service. Deploy native_rpc.py and token_registry.json together under the dedicated unprivileged native service; route its three allowlisted paths through the gateway. Configure the EVM networks and their read-only upstream method policies in the existing eRPC configuration. Update the Pi assets and shared token registry together. Keep actual host configuration, private addresses and credentials outside the public repository. This source directory is not a standalone production installer; the static frontend does not execute Python.
