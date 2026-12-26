# Dispatch AI architecture review

## Web first

Keep the proposed modular FastAPI monolith and PostgreSQL database. Booking touches the customer, transporter and load together. A single database transaction keeps these changes consistent. The public marketplace can operate independently of private fleet scheduling. Introduce the mobile client only once the web contracts are tested.

The current React prototype keeps profiles, loads, offers and a selected offer in browser storage. It supports one role per demo profile. Replace this storage with an asynchronous API client before using real data. Demo identity, browser validation and role checks provide no access control.

## Next web milestone

1. Add FastAPI, SQLAlchemy, Alembic and PostgreSQL. Start with users, roles, user_roles, loads, offers and bookings. Include pickup_date, required_truck_type and optional budget_pkr in the load schema. The pasted ERD omits fields required by the posting form. Use integer PKR or fixed precision decimals for money.
2. Implement /api/v1/auth/register, /auth/login and /users/me under the same version prefix. Hash passwords with Argon2 and resolve identity from authenticated requests. Keep company memberships separate from public roles.
3. Add GET and POST /loads with pagination and route filters. Validate pickup dates in Asia/Karachi, distinct endpoints, positive weights and valid truck types. Return only open, unexpired loads publicly. Provide a separate owner view.
4. Add POST /offers and a scoped listing for the customer and bidding transporter. Enforce one active offer per load and transporter. Keep competing bids private.
5. POST /bookings should accept an offer ID. Lock the load, check ownership and open status, verify that the offer belongs to that load, insert one booking with a unique load_id, close competing offers and mark the load booked in one transaction. Test simultaneous acceptance attempts.

## Fleet and AI

A confirmed booking can enter dispatch once a transporter has a company. Scope vehicles, drivers, trips, assignments and expenses to membership in that company. Test cross-company access and overlapping assignments. Do not publish fleet costs to the marketplace.

Start recommendations by excluding unavailable, incompatible and under-capacity vehicles. The proposed score needs vehicle location, preferred routes and distance data missing from the ERD. Distinguish required truck type from preferences to avoid awarding constant points. Record score components and compare rankings against a nearest-eligible baseline. Estimate trip profit separately from actual expenses. Evaluate price prediction only after collecting historical accepted rates and reserving later trips for testing.
