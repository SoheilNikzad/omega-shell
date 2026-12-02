# Omega Agent — read-only blockchain RPC adapter

This directory contains the deployed public chat adapter, bounded natural-language RPC router and unit tests. The browser continues to use the existing Omega chat API at https://rpcnode.omegadn.ir/omega/chat.

The Python service is intended for a trusted host behind the existing reverse proxy. The RPC router uses the local eRPC gateway and fixed chain/method allowlists; it does not accept arbitrary RPC URLs or methods. The ordinary chat path uses the restricted Hermes omega profile and the local model. No credentials, private profile configuration, state databases or deployment backups are included.

Supported lookups: native balance, TRON USDT balance, individual transaction/receipt, block, and network status. Persian, English and Arabic are handled by a deterministic rules-based router. Unsupported or ambiguous requests are clarified or rejected; upstream errors must not be interpreted as zero balances. A receipt status is not a guarantee of finality. Complete historical balances, wallet history and tracing are not supported. TRON RPC may depend on an external upstream.

Run the offline unit tests (Python 3.10+):
```sh
cd backend/omega-agent
PYTHONDONTWRITEBYTECODE=1 python3 test_blockchain_tools.py
```

Production deployment uses existing service account, reverse proxy and Hermes profile configuration. Do not copy local environment files or credentials into this public repository. This directory is source control, not a standalone production installer; the static frontend does not execute Python.
