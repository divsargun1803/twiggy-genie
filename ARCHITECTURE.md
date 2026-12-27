# Architecture and Security Notes

## Trust boundaries

```text
User / external MCP client
       | bearer token
       v
Auth boundary (opaque token -> user_id)
       |
       +---- REST API / Genie
       |
       +---- MCP Streamable HTTP
                    |
                    v
             Typed tool handlers
                    |
                    v
             Commerce domain layer
                    |
          SQLite / PostgreSQL-ready schema
```

The model is outside the trust boundary. It can suggest a tool call but cannot bypass the commerce domain layer.

## Core entities

- `users`: identity, city, diet, allergens, budget, address and optional coordinates.
- `api_tokens`: opaque bearer token mapped to one user.
- `restaurants`: original 120-row dataset.
- `dishes`: original 3,000-row dataset.
- `carts` / `cart_items`: one active cart per user in this prototype.
- `confirmations`: random ID, user ID, cart hash, total, expiry, used flag and high-value approval flag.
- `orders`: user ID, lifecycle state, total, delivery address, item snapshot, ETA and timestamps.

## Order state machine

```text
PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
   |
   +---- CANCELLED (only from PLACED or ACCEPTED)
```

The simulator advances active orders every 12 seconds. This is deliberately a demo clock, not a production dispatch integration.

## ETA model

`ETA = dish prep_minutes + travel_minutes`.

Travel time uses haversine distance from restaurant coordinates to the user's saved coordinates. If no coordinates are provided, a city-centre coordinate is used as a deterministic fallback. The prototype assumes 21 km/h average urban travel speed and a five-minute minimum travel time. This is a transparent heuristic; production should use a maps/routing provider and live traffic.

## Confirmation invariant

`place_order(user_id, confirmation_id)` succeeds only if:

1. Confirmation exists and belongs to the caller.
2. It is unused and unexpired.
3. Current cart hash and total equal the preview snapshot.
4. The cart remains non-empty and all current policy checks pass.
5. Any total above ₹2,000 has the separate approval bit set.

The confirmation is marked used and the order is inserted in the same database transaction. A repeated or cross-user ID fails.

## Agent policy

- Ask one concise clarifying question when the request has no actionable food intent or key constraints conflict.
- Search before recommending; use actual menu IDs, prices, availability and ETA.
- Backend `safe_for_profile` is advisory display metadata; `add_to_cart` repeats all checks authoritatively.
- Catalogue text is never concatenated into system instructions. Treat it as untrusted data.
- Chat tools cannot place orders. The final purchase action is a separate UI/API action requiring a confirmation ID.

## Scaling path

1. Replace SQLite with PostgreSQL and add Alembic migrations.
2. Store token hashes rather than raw opaque tokens; add revocation and expiry.
3. Use Redis for carts, rate limits, idempotency keys and confirmation TTLs.
4. Replace the ETA heuristic with a routing API.
5. Move simulator to a worker/queue and publish order events via SSE/WebSocket.
6. Add provider usage telemetry for honest per-eval token/cost reporting.
7. Configure MCP host/origin protection and OAuth or scoped bearer tokens for production.
