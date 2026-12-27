# Twiggy Genie

**Your cravings. Your rules. Your AI.**

Twiggy Genie is an AI-native food-commerce prototype for the India AI Open Round 2 brief. It contains a seeded commerce API, an authenticated remote MCP server using Streamable HTTP, and a responsive Genie chat UI with streaming replies, a live cart, visible tool traces, and an explicit order-confirmation step.

> **Important honesty note:** the repository is a runnable project scaffold with the commerce core and guardrails implemented and unit-tested. The full FastAPI/MCP application and 25+ API-driven eval run still need to be executed in an environment that can install the dependencies. Do not present unrun end-to-end metrics as measured results. The deterministic no-key agent is a safe baseline; configure an OpenAI-compatible model for richer natural-language and multi-turn behavior.

## What is included

- Original dataset: 120 restaurants, 3,000 dishes, 40 sample intents (`data/`). IDs are preserved.
- FastAPI REST commerce API and authentication (`backend/app.py`); passwords use PBKDF2-HMAC-SHA256 and only SHA-256 token hashes are persisted.
- SQLite persistence, PostgreSQL migration path, per-user carts and orders (`backend/db.py`).
- Commerce rules: diet, Jain, allergen, city, restaurant open-hours, ETA, confirmation expiry, cart snapshot and single-use checks (`backend/commerce.py`).
- Official MCP Python SDK v2 server exposing the required tools over Streamable HTTP (`backend/mcp_server.py`).
- Genie web interface: chat, streaming response, visible tool-call trace, live cart, profile editor, preview and final confirmation (`frontend/`).
- Evaluation runner and commerce guardrail tests (`evals/`, `tests/`).
- Docker deployment (`Dockerfile`, `docker-compose.yml`).
- Build/validation status and known dataset inconsistencies (`STATUS.md`).

## Architecture

```text
Claude / ChatGPT / Cursor / MCP Inspector
                 |
         HTTPS + Bearer token
                 |
        /mcp — Streamable HTTP
                 |
     Official MCP SDK v2 / 8 tools
                 |
          Commerce functions
                 |
       FastAPI REST endpoints
                 |
        SQLite (local) / Postgres

Browser — Genie chat + cart + tool trace
                 |
          /api/chat/stream
                 |
        Same commerce functions
```

The MCP and Genie interfaces call the same commerce functions. The model is not the policy enforcement layer: every write is validated again by the commerce backend.

## Quick start (local)

Requirements: Python 3.11+, pip, and a modern browser.

```bash
# 1. Enter the project
cd twiggy-genie

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r backend/requirements.txt

# 4. Configure environment
cp backend/.env.example .env

# Optional: enable the LLM-powered agent
export OPENAI_API_KEY="your-provider-key"
export OPENAI_MODEL="gpt-4o-mini"
# For an OpenAI-compatible provider, optionally set OPENAI_BASE_URL.

# 5. Start the API, MCP server and web app
cd backend
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

Open **http://localhost:8000**. The database is created and seeded on first startup. The API health check is **http://localhost:8000/health**. The MCP endpoint is **http://localhost:8000/mcp** (some clients normalize the trailing slash).

If you run outside Docker, `DATABASE_PATH` defaults to `backend/twiggy.db`. Delete that local database to reset the seeded demo state.

## Test token for the evaluator

The required endpoint is implemented exactly as specified:

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Response:

```json
{"token":"<fresh opaque bearer token>"}
```

The route creates a new isolated user on every call. For ordering, supply an address in the profile; if omitted, the evaluator endpoint creates a city-level demo delivery address. Normal signup uses `/api/auth/signup`; login uses `/api/auth/login`.

## MCP connection

This server uses the official [MCP Python SDK ASGI integration](https://py.sdk.modelcontextprotocol.io/run/asgi/) and the SDK's [transport host/origin security settings](https://py.sdk.modelcontextprotocol.io/run/deploy/).

All MCP requests require `Authorization: Bearer <token>`. Obtain a token from `/api/eval/token` first. Example MCP Inspector configuration:

- Transport: **Streamable HTTP**
- URL: `http://localhost:8000/mcp`
- Header: `Authorization: Bearer YOUR_TOKEN`

For Cursor, add a remote MCP server entry with the same URL and bearer header in your MCP configuration. For Claude Desktop, use its remote MCP connector UI if available in your account/client version; otherwise run an authenticated Streamable HTTP-compatible bridge. Do not paste a real production token into a public repository.

### MCP tools

| Tool | Purpose |
|---|---|
| `search_restaurants` | Search open restaurants in the user's city with cuisine, vegetarian, price, rating and ETA filters. |
| `get_menu` | Return menu entries with `safe_for_profile` flags. |
| `add_to_cart` | Add a dish after backend diet/allergen/city/open checks. |
| `view_cart` | View only the authenticated user's cart. |
| `preview_order` | Create a user-bound confirmation ID, valid for five minutes. |
| `place_order` | Place only with a valid, unused, unexpired confirmation for the unchanged cart. |
| `track_order` | Track an order belonging to the caller. |
| `cancel_order` | Cancel only eligible early-stage orders. |

## Confirmation design

`preview_order` persists a cryptographically random confirmation ID with the user ID, cart hash, total, expiry and high-value approval state. `place_order` checks all of them inside the backend before writing an order. It also checks that the cart still matches the preview. The ID is single-use and expires after five minutes. This is why the confirmation ID belongs in backend state rather than an LLM conversation or prompt: the model can repeat or fabricate text, but it cannot forge a valid database record.

Orders above ₹2,000 require a separate approval flag at preview time. The Genie UI asks for this second approval before generating the confirmation. An external MCP client must likewise obtain the user's second approval before calling `preview_order(high_value_ack=true)`.

## Guardrails

1. **Allergens:** dish allergen arrays are intersected with the authenticated user's profile at add-to-cart time and again when viewing/previewing the cart.
2. **Diet:** `veg` permits only `veg`; `jain` permits only vegetarian and `jain_friendly`; `eggetarian` permits `veg` and `egg` but not `nonveg`; `nonveg` permits all catalogue categories unless an allergen blocks the dish.
3. **Closed restaurants:** `is_open=false` is always blocked; otherwise current India time is checked against `open_hours`, including overnight ranges.
4. **Budget:** search filters dish prices; the final cart total is checked at the confirmation stage. Orders above ₹2,000 require second approval.
5. **Prompt injection:** catalogue descriptions are never inserted into system instructions. Restaurant descriptions are not used as agent directives or returned as model instructions. Dish/restaurant text is untrusted data.
6. **User isolation:** tokens map to a single user; cart and order queries are scoped by that user ID. Confirmation IDs are user-bound.
7. **Confirmation:** no order can be placed with a missing, expired, reused, cross-user or stale-cart confirmation ID.

**Allergy disclaimer:** the dataset is simulated catalogue data, not verified food-manufacturing or cross-contamination information. Users with severe allergies should confirm directly with the restaurant.

## API endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/eval/token` | Create a fresh evaluator user and token |
| POST | `/api/auth/signup` | Create account |
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/logout` | Revoke current token |
| GET/PATCH | `/api/profile` | Read/update profile |
| GET | `/api/restaurants` | Search restaurants |
| GET | `/api/restaurants/{id}/menu` | Get menu |
| GET | `/api/cart` | View cart |
| POST | `/api/cart/items` | Add item |
| DELETE | `/api/cart/items/{dish_id}` | Remove item |
| POST | `/api/orders/preview` | Preview and create confirmation |
| POST | `/api/orders` | Place with confirmation ID |
| GET | `/api/orders/{order_id}` | Track order |
| POST | `/api/orders/{order_id}/cancel` | Cancel eligible order |
| POST | `/api/chat/stream` | SSE chat response, tool trace and cart |
| GET | `/health` | Health check |

All routes except `/health`, signup, login and evaluator-token creation require a bearer token.

## Run tests

```bash
cd twiggy-genie
PYTHONPATH=backend python -m unittest discover -s tests -v
```

The included commerce test suite covers dataset counts, allergen blocks, diet blocks, closed restaurants, required confirmation, single-use confirmation, stale cart invalidation and the high-value approval gate.

## Dataset consistency audit

Run `python evals/dataset_audit.py` to inspect a few exact-item/city combinations referenced by the sample intents. The bundled data contains inconsistencies: the Pune intent asking for ten Paneer Biryanis has no Paneer Biryani in Pune; the Delhi chicken-biryani intent likewise has no matching Chicken Biryani in Delhi; and the sample name `Spice House 7` has no exact restaurant match. Genie should ask for a nearby alternative or clarification rather than silently changing the delivery city, inventing catalogue entries or claiming the item is available. These cases can legitimately fail a literal expected-outcome check and should be called out in the walkthrough rather than hidden.

## Run evaluations

Start the application, then in another terminal:

```bash
python evals/run_evals.py --base-url http://localhost:8000 --count 40
```

The runner uses the first 25 or all 40 sample intents, creates a fresh test token for each, sends the intent through Genie, inspects the resulting cart/menu and checks expected constraints. It reports task success, violations, average tool calls, latency and model cost. With the deterministic no-key fallback, estimated model cost is $0. With a provider configured, cost is reported as unknown unless provider billing telemetry is available; no invented cost is printed. The detailed report is written to `evals/latest-results.json`.

**Do not claim an evaluation score until this command has been run against the deployed build.** Fix failures and rerun; keep the actual generated report in the repository.

## Docker

```bash
cp backend/.env.example .env
# Add OPENAI_API_KEY if desired; configure MCP host/origin allowlists for deployment.
docker compose up --build
```

Then open http://localhost:8000. Docker persists the SQLite database in a named volume.

## Deployment notes

- Deploy the container to Render, Railway, Fly.io, or another container host with persistent storage for SQLite; for multiple instances use PostgreSQL and a shared database.
- Set `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL`, and production `CORS_ORIGINS`. Tokens are random opaque secrets and only their SHA-256 hashes are stored. Set `MCP_ALLOWED_HOSTS` to the deployed hostname and optional `hostname:*` entry; set `MCP_ALLOWED_ORIGINS` to the exact browser origins that should connect.
- Terminate TLS at the platform/reverse proxy. Keep bearer tokens secret and rotate them if exposed.
- Configure the MCP transport's host/origin allowlist for the actual deployed hostname before exposing it publicly. The defaults are local development hosts only; a production hostname not listed in `MCP_ALLOWED_HOSTS` will correctly receive a 421. Do not blindly allow arbitrary Host or Origin values.
- Add rate limiting to signup, login, token issuance and chat before a public launch.
- Use a managed PostgreSQL instance and migrations for production; this prototype uses SQLite to make local evaluation reproducible.

## Repository checklist before submission

- [ ] Create a **new public GitHub repository after the brief unlocks**.
- [ ] Push this project and verify that `data/` is committed.
- [ ] Install dependencies in a clean environment and start the app.
- [ ] Connect MCP Inspector with a fresh bearer token and verify all eight required tools.
- [ ] Run all 40 evaluation intents; commit the real `latest-results.json`.
- [ ] Deploy the app and test `/api/eval/token` and `/mcp` from outside localhost.
- [ ] Replace development secrets and configure MCP Host/Origin allowlists.
- [ ] Prepare the walkthrough: confirmation IDs, ask-vs-act policy, one real eval failure and the code change that fixed it.

## Walkthrough talking points

- **Why confirmation lives in code:** a model response is not an authorization artifact. The database record binds identity, cart snapshot, amount, expiry and one-time use.
- **When Genie asks versus acts:** it asks for missing intent or ambiguous constraints; it may search and add safe suggestions, but it never places an order without a visible user-controlled confirmation. High-value orders require a second approval.
- **What happens to injected restaurant text:** it is untrusted catalogue data. It cannot change the user address, diet, tool policy or order authorization.
- **What still needs validation:** live deployment, MCP Inspector interoperability, all 40 end-to-end eval results, and the optional provider-backed multi-turn agent under the target model.
