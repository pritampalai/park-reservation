# Lightning Lane Reservation System

A backend service built with Python FastAPI that manages dynamic Lightning Lane (priority queue) access for Disney-style theme park rides. Staff can configure rides and time slots; the system automatically allocates Lightning Lane capacity as each slot progresses and keeps availability current on every booking or cancellation.

## How it works

Each ride operates with time-based slots (15, 30, or 60-minute windows). When a slot's start time arrives, the system begins opening Lightning Lane capacity using a linear formula:

```
ll_capacity = floor(total_capacity × elapsed_time / slot_duration)
```

At slot start, all capacity belongs to the standard queue. As time passes — simulating physical queue buildup — Lightning Lane capacity grows proportionally until it reaches 100% at slot end. A background cron job applies this formula to all active slots every 5 minutes. Every booking and cancellation also triggers an immediate rebalance on the affected slot.

## Project structure

```
park-reservation/
├── main.py                    # FastAPI app, APScheduler cron, static file serving
├── database.py                # SQLite + SQLAlchemy session setup
├── models.py                  # ORM models: Ride, Slot, Reservation
├── schemas.py                 # Pydantic request/response schemas
├── services/
│   └── slot_manager.py        # LL allocation formula, cron rebalancer, slot generator
├── routers/
│   ├── rides.py               # Ride management and slot generation endpoints
│   └── reservations.py        # Booking and cancellation endpoints
├── static/
│   ├── style.css              # Shared CSS
│   ├── app.js                 # Shared JS utilities (API client, formatters)
│   ├── index.html             # Staff dashboard
│   └── booking.html           # Guest booking page
├── tests/
│   ├── conftest.py            # Pytest fixtures (client, ride, slots, booking)
│   ├── test_pages.py          # Health check and UI page tests
│   ├── test_rides.py          # Ride CRUD and slot generation tests
│   └── test_reservations.py   # Booking, cancellation, and capacity enforcement tests
└── requirements.txt
```

## Setup

**Requirements:** Python 3.10+

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

The SQLite database (`lightning_lane.db`) is created automatically on first start.

## Testing

The test suite uses pytest with FastAPI's `TestClient` backed by a separate SQLite test database. Each test runs against a clean database — tables are created before the test and dropped after.

```bash
python -m pytest tests/ -v
```

**24 tests across 3 modules:**

| Module | Tests |
|--------|-------|
| `test_pages.py` | Health check, staff dashboard, booking page, API docs |
| `test_rides.py` | Ride CRUD, duplicate name rejection, slot generation, time-based LL formula, rebalance |
| `test_reservations.py` | LL booking, multi-guest booking, slot count accuracy, cancellation, double-cancel, capacity overflow |

## Pages

| URL | Description |
|-----|-------------|
| `http://localhost:8000/` | Staff dashboard — create rides, generate slots, monitor LL status |
| `http://localhost:8000/booking` | Guest booking — reserve and cancel Lightning Lane slots |
| `http://localhost:8000/docs` | Interactive API docs (Swagger UI) |

## API reference

### Rides

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/rides/` | Create a ride with capacity and slot interval |
| `GET` | `/rides/` | List all rides |
| `GET` | `/rides/{id}` | Get a single ride |
| `POST` | `/rides/{id}/slots` | Generate time slots for a ride on a given day |
| `GET` | `/rides/{id}/slots` | List all slots for a ride |

**Create ride — request body**
```json
{
  "name": "Space Mountain",
  "capacity_per_slot": 50,
  "slot_interval_minutes": 30
}
```

**Generate slots — request body**
```json
{
  "date": "2026-07-01",
  "park_open_time": "09:00",
  "park_close_time": "22:00"
}
```

### Reservations

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/reservations/` | Book a Lightning Lane slot |
| `GET` | `/reservations/{id}` | Get a reservation |
| `DELETE` | `/reservations/{id}` | Cancel a reservation |

**Book a slot — request body**
```json
{
  "slot_id": 12,
  "guest_name": "Alice"
}
```

Booking fails with `409` if LL is not yet active for the slot or if no capacity remains.

### Admin

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/admin/rebalance` | Immediately rebalance all active slots (useful for testing without waiting for the 5-minute cron) |

## Slot lifecycle

```
Slot generated → ll_active=False, ll_capacity=0
       ↓
Slot start time reached (cron or generate_slots detects it)
       ↓
ll_active=True, ll_capacity grows every 5 min via cron
       ↓
Guest books LL → ll_booked++, rebalance runs on slot
       ↓
Guest cancels  → ll_booked--, rebalance runs on slot
       ↓
Slot end time  → slot no longer rebalanced (historical)
```

`ll_capacity` can never drop below `ll_booked` — existing bookings are always protected.

## Data model

**Ride** — `id`, `name`, `capacity_per_slot`, `slot_interval_minutes`

**Slot** — `id`, `ride_id`, `start_time`, `end_time`, `total_capacity`, `ll_capacity`, `standard_capacity`, `ll_booked`, `standard_booked`, `ll_active`

**Reservation** — `id`, `slot_id`, `guest_name`, `status` (`active` | `cancelled`), `created_at`

## Example walkthrough

```bash
# 1. Create a ride
curl -X POST http://localhost:8000/rides/ \
  -H "Content-Type: application/json" \
  -d '{"name":"Haunted Mansion","capacity_per_slot":40,"slot_interval_minutes":30}'

# 2. Generate today's slots
curl -X POST http://localhost:8000/rides/1/slots \
  -H "Content-Type: application/json" \
  -d '{"date":"2026-07-01","park_open_time":"09:00","park_close_time":"22:00"}'

# 3. Force rebalance (or wait up to 5 min for cron)
curl -X POST http://localhost:8000/admin/rebalance

# 4. Check slot availability
curl http://localhost:8000/rides/1/slots

# 5. Book a Lightning Lane slot
curl -X POST http://localhost:8000/reservations/ \
  -H "Content-Type: application/json" \
  -d '{"slot_id":3,"guest_name":"Alice"}'

# 6. Cancel a reservation
curl -X DELETE http://localhost:8000/reservations/1
```
