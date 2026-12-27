# Build Status — 27 Dec 2026

## Implemented in this project snapshot

- [x] Dataset copied without changing original IDs: 120 restaurants, 3,000 dishes, 40 intents.
- [x] SQLite schema, dataset seeding and per-user cart/order isolation.
- [x] `/api/eval/token` contract and signup/login/logout/profile routes.
- [x] Diet/allergen/Jain/open-hours/city checks in commerce code.
- [x] Haversine-based ETA heuristic using saved coordinates or city-centre fallback.
- [x] Cart preview, address/cart snapshot binding, 5-minute expiry, single-use and user-bound confirmation IDs.
- [x] Separate approval gate for totals above ₹2,000.
- [x] Order simulator and cancellation rules.
- [x] Eight MCP tool handlers using official MCP Python SDK v2 and Streamable HTTP mounting.
- [x] Genie chat UI, optional OpenAI-compatible tool calling, SSE response streaming, tool trace and live cart.
- [x] Dataset audit script, API-driven 40-intent evaluation runner, Docker configuration and architecture notes.

## Validation completed here

- 14 commerce unit tests passed.
- Python syntax compilation passed for backend, tests and eval scripts.
- Browser JavaScript syntax check passed.
- Dataset audit confirmed the 120/3,000/40 dataset counts and surfaced sample-intent/catalogue mismatches.
- ZIP archive integrity check passed.

## Not yet validated / actions required before claiming submission-ready

- Full FastAPI/MCP startup and real MCP Inspector interoperability were not executed in this environment: the MCP SDK package was not installed and outbound package installation was unavailable.
- The 25+/40 API-driven evaluation suite has not been run; no task-success or latency numbers are claimed.
- No cloud deployment has been created or smoke-tested.
- No public GitHub repository has been created or pushed. The brief says the repository must be created after unlock; do that at the appropriate time.

## Dataset conflicts to disclose

- The Pune sample intent requests Paneer Biryani, but the Pune catalogue has zero matching dishes.
- The Delhi sample intent requests Chicken Biryani, but the Delhi catalogue has zero matching dishes.
- The sample restaurant name `Spice House 7` has zero exact matches.

The safe behavior is to ask the user for an alternative rather than invent availability or change the delivery city. If the official evaluator expects those impossible catalogue actions, record the mismatch honestly and explain it in the walkthrough.
