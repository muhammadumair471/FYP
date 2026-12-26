# Dispatch AI endpoint reference

[Contract rules and setup](README.md) · [OpenAPI 3.1](openapi.json)

All IDs, tokens, quantities, locations and prices in examples are synthetic. Example values are illustrative for each operation independently. Parameterized paths use UUIDs. JSON field constraints and enum lists are authoritative in OpenAPI. A dash for the body means send no body. Errors use the single envelope in README.md. All operations except registration, login, refresh and logout require a bearer session.

## Identity and roles

### 1 · POST /api/v1/auth/register

Register one account. **Access** Public.

Trim and lowercase email, require uniqueness. Password 12–128 characters, hash with Argon2id. No privileged sign-up. Transporter activation creates a personal carrier.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 409, 415, 422, 429, 500, 503

**Request** 

~~~json
{
  "email": "demo@example.invalid",
  "password": "Only-a-fake-example!",
  "full_name": "Demo User",
  "initial_role": "customer"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "full_name": "Demo User",
  "email": "demo@example.invalid",
  "phone": null,
  "roles": [
    "customer"
  ],
  "personal_carrier_id": null
}
~~~

### 2 · POST /api/v1/auth/login

Start browser session. **Access** Public.

Rate limit. Use a generic 401 for bad credentials or suspended accounts. Return a refresh cookie and CSRF token.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 415, 422, 429, 500, 503

**Request** 

~~~json
{
  "email": "demo@example.invalid",
  "password": "Only-a-fake-example!"
}
~~~

**Response 200** 

~~~json
{
  "access_token": "FAKE.JWT.DEMO",
  "token_type": "Bearer",
  "expires_in": 900,
  "csrf_token": "DEMO-CSRF-NOT-A-SECRET"
}
~~~

### 3 · POST /api/v1/auth/refresh

Rotate credentials. **Access** Active refresh session.

Verify origin, CSRF and unrevoked refresh digest. Rotate once and revoke on reuse.

- **Headers beyond session** dispatch_refresh cookie and X-CSRF-Token
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "access_token": "FAKE.JWT.DEMO",
  "token_type": "Bearer",
  "expires_in": 900,
  "csrf_token": "DEMO-CSRF-NOT-A-SECRET"
}
~~~

### 4 · POST /api/v1/auth/logout

End current session. **Access** Refresh session.

Verify origin and CSRF. Revoke session and expire the cookie. Discard local tokens even after 401.

- **Headers beyond session** dispatch_refresh cookie and X-CSRF-Token
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 204** No body.

### 5 · GET /api/v1/users/me

Read profile. **Access** Signed-in user.

Resolve the account from the token only.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "full_name": "Demo User",
  "email": "demo@example.invalid",
  "phone": null,
  "roles": [
    "customer"
  ],
  "personal_carrier_id": null
}
~~~

### 6 · PATCH /api/v1/users/me

Update personal details. **Access** Signed-in user.

At least one field. Trim name. Null clears phone. No role, password or email edits.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503

**Request** 

~~~json
{
  "full_name": "Demo User",
  "phone": null
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "full_name": "Demo User",
  "email": "demo@example.invalid",
  "phone": null,
  "roles": [
    "customer"
  ],
  "personal_carrier_id": null
}
~~~

### 7 · GET /api/v1/users/me/roles

Read effective grants. **Access** Signed-in user.

Return active grants only. Empty arrays are valid. Staff privileges apply only within the named company.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "global_roles": [
    "customer"
  ],
  "memberships": [
    {
      "membership_id": "00000000-0000-4000-8000-000000000003",
      "company_id": "00000000-0000-4000-8000-000000000002",
      "carrier_id": "00000000-0000-4000-8000-000000000016",
      "roles": [
        "owner"
      ],
      "can_bid": true
    }
  ]
}
~~~

### 8 · POST /api/v1/users/me/roles

Activate a public role. **Access** Signed-in user.

Only customer or transporter. Reuse account. Repeated activation returns the existing role. Never grant admin or staff here.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503

**Request** 

~~~json
{
  "role": "customer"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "full_name": "Demo User",
  "email": "demo@example.invalid",
  "phone": null,
  "roles": [
    "customer"
  ],
  "personal_carrier_id": null
}
~~~

## Companies and memberships

### 9 · GET /api/v1/companies

List my companies. **Access** Signed-in user.

Only active memberships. No searchable tenant directory.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, status=active
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000002",
      "name": "Demo Logistics",
      "carrier_id": "00000000-0000-4000-8000-000000000016",
      "status": "active"
    }
  ],
  "next_cursor": null
}
~~~

### 10 · POST /api/v1/companies

Create company. **Access** Signed-in user.

Create the company, scoped owner membership and carrier atomically. No implicit transporter grant.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503

**Request** 

~~~json
{
  "name": "Demo Logistics"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000002",
  "name": "Demo Logistics",
  "carrier_id": "00000000-0000-4000-8000-000000000016",
  "status": "active"
}
~~~

### 11 · GET /api/v1/companies/{companyId}

Read workspace. **Access** Active member.

Return the selected company only.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000002",
  "name": "Demo Logistics",
  "carrier_id": "00000000-0000-4000-8000-000000000016",
  "status": "active"
}
~~~

### 12 · PATCH /api/v1/companies/{companyId}

Rename company. **Access** Fleet Owner.

Trim and reject blank names. Status changes use moderation.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002

**Request** 

~~~json
{
  "name": "Demo Logistics"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000002",
  "name": "Demo Logistics",
  "carrier_id": "00000000-0000-4000-8000-000000000016",
  "status": "active"
}
~~~

### 13 · GET /api/v1/companies/{companyId}/members

Read staff roster. **Access** Fleet Owner.

Only this company. Role filter matches active flags.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, status=active, role=owner
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/members

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000003",
      "user_id": "00000000-0000-4000-8000-000000000001",
      "company_id": "00000000-0000-4000-8000-000000000002",
      "is_owner": false,
      "is_dispatcher": true,
      "is_driver": false,
      "can_bid": false,
      "status": "active"
    }
  ],
  "next_cursor": null
}
~~~

### 14 · POST /api/v1/companies/{companyId}/members

Invite existing account. **Access** Fleet Owner.

Require at least one permission and one membership per company and account. Reissue revoked invitations through a fresh invitation state.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/members

**Request** 

~~~json
{
  "email": "demo@example.invalid",
  "is_owner": false,
  "is_dispatcher": true,
  "is_driver": false,
  "can_bid": false
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000003",
  "user_id": "00000000-0000-4000-8000-000000000001",
  "company_id": "00000000-0000-4000-8000-000000000002",
  "is_owner": false,
  "is_dispatcher": true,
  "is_driver": false,
  "can_bid": false,
  "status": "invited"
}
~~~

### 15 · GET /api/v1/users/me/invitations

Find pending invitations. **Access** Signed-in user.

Only invitations addressed to the current account.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "membership_id": "00000000-0000-4000-8000-000000000003",
      "company_id": "00000000-0000-4000-8000-000000000002",
      "company_name": "Demo Logistics",
      "is_owner": false,
      "is_dispatcher": true,
      "is_driver": false,
      "can_bid": false
    }
  ],
  "next_cursor": null
}
~~~

### 16 · POST /api/v1/companies/{companyId}/members/{memberId}/accept

Accept staff invitation. **Access** Invited account.

Invitee must match pending row. No self-selected permissions.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/members/00000000-0000-4000-8000-000000000003/accept

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000003",
  "user_id": "00000000-0000-4000-8000-000000000001",
  "company_id": "00000000-0000-4000-8000-000000000002",
  "is_owner": false,
  "is_dispatcher": true,
  "is_driver": false,
  "can_bid": false,
  "status": "active"
}
~~~

### 17 · PATCH /api/v1/companies/{companyId}/members/{memberId}

Replace staff permissions. **Access** Fleet Owner.

Supply all flags. Keep at least one active owner under a company lock. Bid action additionally requires Transporter.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/members/00000000-0000-4000-8000-000000000003

**Request** 

~~~json
{
  "is_owner": false,
  "is_dispatcher": true,
  "is_driver": false,
  "can_bid": false
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000003",
  "user_id": "00000000-0000-4000-8000-000000000001",
  "company_id": "00000000-0000-4000-8000-000000000002",
  "is_owner": false,
  "is_dispatcher": true,
  "is_driver": false,
  "can_bid": false,
  "status": "active"
}
~~~

### 18 · DELETE /api/v1/companies/{companyId}/members/{memberId}

Revoke membership. **Access** Fleet Owner.

Revoke rather than delete. Preserve last owner. Resolve active assignments first. Recheck access on next request.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/members/00000000-0000-4000-8000-000000000003

**Request** —

**Response 204** No body.

## Catalog and fleet resources

### 19 · GET /api/v1/locations

Find supported cities. **Access** Signed-in user.

Active cities only. No street addresses.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, city=Demo City, province=Demo Province
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000030",
      "city": "Demo City",
      "province": "Demo Province"
    }
  ],
  "next_cursor": null
}
~~~

### 20 · GET /api/v1/vehicle-categories

Find active vehicle categories. **Access** Signed-in user.

No capacity is implied by a label.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000004",
      "label": "Mazda",
      "status": "active"
    }
  ],
  "next_cursor": null
}
~~~

### 21 · GET /api/v1/companies/{companyId}/vehicles

List company vehicles. **Access** Fleet Owner or Dispatcher.

Only the selected scope. Filter minimum capacity inclusively.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, category_id=00000000-0000-4000-8000-000000000004, city_id=00000000-0000-4000-8000-000000000030, min_capacity_kg=4000.000, status=available
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/vehicles

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000005",
      "category_id": "00000000-0000-4000-8000-000000000004",
      "registration": "DEMO-000",
      "capacity_kg": "5000.000",
      "city_id": "00000000-0000-4000-8000-000000000030",
      "available_from": "2032-03-11",
      "available_until": "2032-04-01",
      "status": "available"
    }
  ],
  "next_cursor": null
}
~~~

### 22 · POST /api/v1/companies/{companyId}/vehicles

Register vehicle. **Access** Fleet Owner.

Active category and city. Require actual registered kg greater than zero, normalized live registration unique per owner, and start before exclusive end. Never infer kg from category.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/vehicles

**Request** 

~~~json
{
  "category_id": "00000000-0000-4000-8000-000000000004",
  "registration": "DEMO-000",
  "capacity_kg": "5000.000",
  "city_id": "00000000-0000-4000-8000-000000000030",
  "available_from": "2032-03-11",
  "available_until": "2032-04-01"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000005",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "registration": "DEMO-000",
  "capacity_kg": "5000.000",
  "city_id": "00000000-0000-4000-8000-000000000030",
  "available_from": "2032-03-11",
  "available_until": "2032-04-01",
  "status": "available"
}
~~~

### 23 · GET /api/v1/companies/{companyId}/vehicles/{vehicleId}

Read vehicle. **Access** Fleet Owner or Dispatcher.

Resolve within owner scope. No document keys.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/vehicles/00000000-0000-4000-8000-000000000005

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000005",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "registration": "DEMO-000",
  "capacity_kg": "5000.000",
  "city_id": "00000000-0000-4000-8000-000000000030",
  "available_from": "2032-03-11",
  "available_until": "2032-04-01",
  "status": "available"
}
~~~

### 24 · PATCH /api/v1/companies/{companyId}/vehicles/{vehicleId}

Update vehicle. **Access** Fleet Owner.

Active category and city. Require actual registered kg greater than zero, normalized live registration unique per owner, and start before exclusive end. Never infer kg from category. Reject changes invalidating an active assignment.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/vehicles/00000000-0000-4000-8000-000000000005

**Request** 

~~~json
{
  "category_id": "00000000-0000-4000-8000-000000000004",
  "registration": "DEMO-000",
  "capacity_kg": "5000.000",
  "city_id": "00000000-0000-4000-8000-000000000030",
  "available_from": "2032-03-11",
  "available_until": "2032-04-01",
  "status": "available"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000005",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "registration": "DEMO-000",
  "capacity_kg": "5000.000",
  "city_id": "00000000-0000-4000-8000-000000000030",
  "available_from": "2032-03-11",
  "available_until": "2032-04-01",
  "status": "available"
}
~~~

### 25 · DELETE /api/v1/companies/{companyId}/vehicles/{vehicleId}

Retire vehicle. **Access** Fleet Owner.

Reject active reservations. Preserve historical references.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/vehicles/00000000-0000-4000-8000-000000000005

**Request** —

**Response 204** No body.

### 26 · GET /api/v1/users/me/vehicles

List my personal vehicles. **Access** Personal Transporter.

Only the selected scope. Filter minimum capacity inclusively.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, category_id=00000000-0000-4000-8000-000000000004, city_id=00000000-0000-4000-8000-000000000030, min_capacity_kg=4000.000, status=available
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000005",
      "category_id": "00000000-0000-4000-8000-000000000004",
      "registration": "DEMO-000",
      "capacity_kg": "5000.000",
      "city_id": "00000000-0000-4000-8000-000000000030",
      "available_from": "2032-03-11",
      "available_until": "2032-04-01",
      "status": "available"
    }
  ],
  "next_cursor": null
}
~~~

### 27 · POST /api/v1/users/me/vehicles

Register vehicle. **Access** Personal Transporter.

Active category and city. Require actual registered kg greater than zero, normalized live registration unique per owner, and start before exclusive end. Never infer kg from category.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503

**Request** 

~~~json
{
  "category_id": "00000000-0000-4000-8000-000000000004",
  "registration": "DEMO-000",
  "capacity_kg": "5000.000",
  "city_id": "00000000-0000-4000-8000-000000000030",
  "available_from": "2032-03-11",
  "available_until": "2032-04-01"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000005",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "registration": "DEMO-000",
  "capacity_kg": "5000.000",
  "city_id": "00000000-0000-4000-8000-000000000030",
  "available_from": "2032-03-11",
  "available_until": "2032-04-01",
  "status": "available"
}
~~~

### 28 · GET /api/v1/users/me/vehicles/{vehicleId}

Read vehicle. **Access** Personal Transporter.

Resolve within owner scope. No document keys.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/users/me/vehicles/00000000-0000-4000-8000-000000000005

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000005",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "registration": "DEMO-000",
  "capacity_kg": "5000.000",
  "city_id": "00000000-0000-4000-8000-000000000030",
  "available_from": "2032-03-11",
  "available_until": "2032-04-01",
  "status": "available"
}
~~~

### 29 · PATCH /api/v1/users/me/vehicles/{vehicleId}

Update vehicle. **Access** Personal Transporter.

Active category and city. Require actual registered kg greater than zero, normalized live registration unique per owner, and start before exclusive end. Never infer kg from category. Reject changes invalidating an active assignment.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/users/me/vehicles/00000000-0000-4000-8000-000000000005

**Request** 

~~~json
{
  "category_id": "00000000-0000-4000-8000-000000000004",
  "registration": "DEMO-000",
  "capacity_kg": "5000.000",
  "city_id": "00000000-0000-4000-8000-000000000030",
  "available_from": "2032-03-11",
  "available_until": "2032-04-01",
  "status": "available"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000005",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "registration": "DEMO-000",
  "capacity_kg": "5000.000",
  "city_id": "00000000-0000-4000-8000-000000000030",
  "available_from": "2032-03-11",
  "available_until": "2032-04-01",
  "status": "available"
}
~~~

### 30 · DELETE /api/v1/users/me/vehicles/{vehicleId}

Retire vehicle. **Access** Personal Transporter.

Reject active reservations. Preserve historical references.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/users/me/vehicles/00000000-0000-4000-8000-000000000005

**Request** —

**Response 204** No body.

### 31 · GET /api/v1/companies/{companyId}/drivers

List drivers. **Access** Fleet Owner or Dispatcher.

Restrict to selected company. No licence numbers in roster.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, status=available
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/drivers

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000006",
      "user_id": "00000000-0000-4000-8000-000000000001",
      "display_name": "Demo Driver",
      "status": "available"
    }
  ],
  "next_cursor": null
}
~~~

### 32 · POST /api/v1/companies/{companyId}/drivers

Register driver. **Access** Fleet Owner.

One active driver membership in this company. Unique driver account and live licence in company.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/drivers

**Request** 

~~~json
{
  "user_id": "00000000-0000-4000-8000-000000000001",
  "license_number": "DEMO-LICENCE"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000006",
  "user_id": "00000000-0000-4000-8000-000000000001",
  "display_name": "Demo Driver",
  "status": "available"
}
~~~

### 33 · GET /api/v1/companies/{companyId}/drivers/{driverId}

Read driver availability. **Access** Fleet Owner or Dispatcher.

Same company only. Exclude private document contents.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/drivers/00000000-0000-4000-8000-000000000006

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000006",
  "user_id": "00000000-0000-4000-8000-000000000001",
  "display_name": "Demo Driver",
  "status": "available"
}
~~~

### 34 · PATCH /api/v1/companies/{companyId}/drivers/{driverId}

Edit driver. **Access** Fleet Owner.

Unique live licence and valid membership. Resolve conflicting trips first.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/drivers/00000000-0000-4000-8000-000000000006

**Request** 

~~~json
{
  "license_number": "DEMO-LICENCE",
  "status": "available"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000006",
  "user_id": "00000000-0000-4000-8000-000000000001",
  "display_name": "Demo Driver",
  "status": "available"
}
~~~

### 35 · DELETE /api/v1/companies/{companyId}/drivers/{driverId}

Retire driver. **Access** Fleet Owner.

No active reservations. Preserve history and revoke driver permission where applicable.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/drivers/00000000-0000-4000-8000-000000000006

**Request** —

**Response 204** No body.

### 36 · GET /api/v1/companies/{companyId}/vehicles/{vehicleId}/documents

List private document metadata. **Access** Fleet Owner.

Only the selected asset. Never expose storage keys.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/vehicles/00000000-0000-4000-8000-000000000005/documents

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000018",
      "status": "ready",
      "mime_type": "image/jpeg",
      "size_bytes": 1024,
      "kind": "supporting_document"
    }
  ],
  "next_cursor": null
}
~~~

### 37 · POST /api/v1/companies/{companyId}/vehicles/{vehicleId}/documents

Attach private document. **Access** Fleet Owner.

One decoded JPEG or PNG, at most 5,000,000 bytes. Reject invalid content, re-encode and strip metadata. Store privately. Infer owner from path. Set kind to supporting_document. This does not submit it to an admin.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 413, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/vehicles/00000000-0000-4000-8000-000000000005/documents

**Request** multipart/form-data with one binary file part named file.

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000018",
  "status": "ready",
  "mime_type": "image/jpeg",
  "size_bytes": 1024,
  "kind": "supporting_document"
}
~~~

### 38 · GET /api/v1/companies/{companyId}/vehicles/{vehicleId}/documents/{documentId}

Read private document. **Access** Fleet Owner.

Check parent and document scope on every request. Ready files only.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/vehicles/00000000-0000-4000-8000-000000000005/documents/00000000-0000-4000-8000-000000000018

**Request** —

**Response 200** Binary JPEG or PNG.

### 39 · DELETE /api/v1/companies/{companyId}/vehicles/{vehicleId}/documents/{documentId}

Retire private document. **Access** Fleet Owner.

Remove access and retain historical metadata.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/vehicles/00000000-0000-4000-8000-000000000005/documents/00000000-0000-4000-8000-000000000018

**Request** —

**Response 204** No body.

### 40 · GET /api/v1/companies/{companyId}/drivers/{driverId}/documents

List private document metadata. **Access** Fleet Owner.

Only the selected asset. Never expose storage keys.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/drivers/00000000-0000-4000-8000-000000000006/documents

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000018",
      "status": "ready",
      "mime_type": "image/jpeg",
      "size_bytes": 1024,
      "kind": "supporting_document"
    }
  ],
  "next_cursor": null
}
~~~

### 41 · POST /api/v1/companies/{companyId}/drivers/{driverId}/documents

Attach private document. **Access** Fleet Owner.

One decoded JPEG or PNG, at most 5,000,000 bytes. Reject invalid content, re-encode and strip metadata. Store privately. Infer owner from path. Set kind to supporting_document. This does not submit it to an admin.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 413, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/drivers/00000000-0000-4000-8000-000000000006/documents

**Request** multipart/form-data with one binary file part named file.

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000018",
  "status": "ready",
  "mime_type": "image/jpeg",
  "size_bytes": 1024,
  "kind": "supporting_document"
}
~~~

### 42 · GET /api/v1/companies/{companyId}/drivers/{driverId}/documents/{documentId}

Read private document. **Access** Fleet Owner.

Check parent and document scope on every request. Ready files only.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/drivers/00000000-0000-4000-8000-000000000006/documents/00000000-0000-4000-8000-000000000018

**Request** —

**Response 200** Binary JPEG or PNG.

### 43 · DELETE /api/v1/companies/{companyId}/drivers/{driverId}/documents/{documentId}

Retire private document. **Access** Fleet Owner.

Remove access and retain historical metadata.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/drivers/00000000-0000-4000-8000-000000000006/documents/00000000-0000-4000-8000-000000000018

**Request** —

**Response 204** No body.

### 44 · GET /api/v1/companies/{companyId}/blocks

List maintenance and leave. **Access** Fleet Owner or Dispatcher.

Use at most one resource ID. Time filters select overlapping windows.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, vehicle_id=00000000-0000-4000-8000-000000000005, driver_id=00000000-0000-4000-8000-000000000006, from=2032-03-11T10:00:00+05:00, to=2032-03-11T18:00:00+05:00
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/blocks

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000019",
      "vehicle_id": "00000000-0000-4000-8000-000000000005",
      "driver_id": null,
      "start_at": "2032-03-11T10:00:00+05:00",
      "end_at": "2032-03-11T18:00:00+05:00",
      "reason": "Synthetic review note",
      "status": "active"
    }
  ],
  "next_cursor": null
}
~~~

### 45 · POST /api/v1/companies/{companyId}/blocks

Block a truck or driver. **Access** Fleet Owner.

Exactly one of vehicle_id and driver_id. Lock that resource. Reject active reservation conflicts.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/blocks

**Request** 

~~~json
{
  "vehicle_id": "00000000-0000-4000-8000-000000000005",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "reason": "Synthetic review note"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000019",
  "vehicle_id": "00000000-0000-4000-8000-000000000005",
  "driver_id": null,
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "reason": "Synthetic review note",
  "status": "active"
}
~~~

### 46 · DELETE /api/v1/companies/{companyId}/blocks/{blockId}

Cancel a resource block. **Access** Fleet Owner.

Only an active block in the selected company.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/blocks/00000000-0000-4000-8000-000000000019

**Request** —

**Response 204** No body.

## Shipments and protected images

> Implementation update for operations 47–58. See [customer shipments](../../../backend/LOADS.md) for required pickup windows, private stops, dimensions and the current marketplace projection. Free text, photos and exact stops remain customer-only. The examples below describe the original design.

### 47 · GET /api/v1/loads

Search eligible freight. **Access** Transporter acting personally or with a company bidding mandate.

Return only open unexpired listings the carrier can serve. Exclude self, check actual registered kg, category and declared pickup availability before pagination.

- **Headers beyond session** X-Carrier-Id
- **Query** limit 1–100 (default 25), cursor, pickup_id=00000000-0000-4000-8000-000000000030, destination_id=00000000-0000-4000-8000-000000000031, pickup_date=2032-03-11, category_id=00000000-0000-4000-8000-000000000004
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000007",
      "pickup_id": "00000000-0000-4000-8000-000000000030",
      "destination_id": "00000000-0000-4000-8000-000000000031",
      "pickup_date": "2032-03-11",
      "goods_type": "Demo cartons",
      "weight_kg": "4000.000",
      "category_id": "00000000-0000-4000-8000-000000000004",
      "notes": "Synthetic cargo only",
      "budget_pkr": "100.00",
      "status": "open"
    }
  ],
  "next_cursor": null
}
~~~

### 48 · GET /api/v1/users/me/loads

List customer shipments. **Access** Customer.

Only my shipments, including drafts and history.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, pickup_id=00000000-0000-4000-8000-000000000030, destination_id=00000000-0000-4000-8000-000000000031, pickup_date=2032-03-11, category_id=00000000-0000-4000-8000-000000000004, status=draft
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000007",
      "pickup_id": "00000000-0000-4000-8000-000000000030",
      "destination_id": "00000000-0000-4000-8000-000000000031",
      "pickup_date": "2032-03-11",
      "goods_type": "Demo cartons",
      "weight_kg": "4000.000",
      "category_id": "00000000-0000-4000-8000-000000000004",
      "notes": "Synthetic cargo only",
      "budget_pkr": "100.00",
      "status": "draft"
    }
  ],
  "next_cursor": null
}
~~~

### 49 · POST /api/v1/loads

Save a customer draft. **Access** Customer.

An empty object is allowed. Validate supplied values. Require two distinct active cities, pickup date today or later in Asia/Karachi, nonblank goods, positive kg and active vehicle category at publication. Notes and positive indicative budget optional.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503

**Request** 

~~~json
{
  "pickup_id": "00000000-0000-4000-8000-000000000030",
  "destination_id": "00000000-0000-4000-8000-000000000031",
  "pickup_date": "2032-03-11",
  "goods_type": "Demo cartons",
  "weight_kg": "4000.000",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "notes": "Synthetic cargo only",
  "budget_pkr": "100.00"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000007",
  "pickup_id": "00000000-0000-4000-8000-000000000030",
  "destination_id": "00000000-0000-4000-8000-000000000031",
  "pickup_date": "2032-03-11",
  "goods_type": "Demo cartons",
  "weight_kg": "4000.000",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "notes": "Synthetic cargo only",
  "budget_pkr": "100.00",
  "status": "draft"
}
~~~

### 50 · GET /api/v1/loads/{loadId}

Read own shipment. **Access** Customer owning the load.

Customer ownership required, including drafts.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/loads/00000000-0000-4000-8000-000000000007

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000007",
  "pickup_id": "00000000-0000-4000-8000-000000000030",
  "destination_id": "00000000-0000-4000-8000-000000000031",
  "pickup_date": "2032-03-11",
  "goods_type": "Demo cartons",
  "weight_kg": "4000.000",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "notes": "Synthetic cargo only",
  "budget_pkr": "100.00",
  "status": "draft"
}
~~~

### 51 · GET /api/v1/marketplace/loads/{loadId}

Inspect an open listing. **Access** Transporter acting personally or with a company bidding mandate.

Apply the same eligibility rules as search. Never return contact details or bids.

- **Headers beyond session** X-Carrier-Id
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/marketplace/loads/00000000-0000-4000-8000-000000000007

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000007",
  "pickup_id": "00000000-0000-4000-8000-000000000030",
  "destination_id": "00000000-0000-4000-8000-000000000031",
  "pickup_date": "2032-03-11",
  "goods_type": "Demo cartons",
  "weight_kg": "4000.000",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "notes": "Synthetic cargo only",
  "budget_pkr": "100.00",
  "status": "open"
}
~~~

### 52 · PATCH /api/v1/loads/{loadId}

Edit shipment. **Access** Customer owning the load.

Draft or open without any bid history. Merge changes and revalidate. Require two distinct active cities, pickup date today or later in Asia/Karachi, nonblank goods, positive kg and active vehicle category at publication. Notes and positive indicative budget optional.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/loads/00000000-0000-4000-8000-000000000007

**Request** 

~~~json
{
  "pickup_id": "00000000-0000-4000-8000-000000000030",
  "destination_id": "00000000-0000-4000-8000-000000000031",
  "pickup_date": "2032-03-11",
  "goods_type": "Demo cartons",
  "weight_kg": "4000.000",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "notes": "Synthetic cargo only",
  "budget_pkr": "100.00"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000007",
  "pickup_id": "00000000-0000-4000-8000-000000000030",
  "destination_id": "00000000-0000-4000-8000-000000000031",
  "pickup_date": "2032-03-11",
  "goods_type": "Demo cartons",
  "weight_kg": "4000.000",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "notes": "Synthetic cargo only",
  "budget_pkr": "100.00",
  "status": "draft"
}
~~~

### 53 · POST /api/v1/loads/{loadId}/publish

Publish a draft. **Access** Customer owning the load.

Require two distinct active cities, pickup date today or later in Asia/Karachi, nonblank goods, positive kg and active vehicle category at publication. Notes and positive indicative budget optional. All retained images must be ready.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/loads/00000000-0000-4000-8000-000000000007/publish

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000007",
  "pickup_id": "00000000-0000-4000-8000-000000000030",
  "destination_id": "00000000-0000-4000-8000-000000000031",
  "pickup_date": "2032-03-11",
  "goods_type": "Demo cartons",
  "weight_kg": "4000.000",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "notes": "Synthetic cargo only",
  "budget_pkr": "100.00",
  "status": "open"
}
~~~

### 54 · POST /api/v1/loads/{loadId}/cancel

Close an unbooked shipment. **Access** Customer owning the load.

Draft or open only. Close all bids atomically. For a booked job use booking cancellation.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/loads/00000000-0000-4000-8000-000000000007/cancel

**Request** 

~~~json
{
  "reason": "Synthetic review note"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000007",
  "status": "cancelled"
}
~~~

### 55 · GET /api/v1/loads/{loadId}/images

List image metadata. **Access** Owner, eligible carrier or winning carrier.

Only the owner sees pending or failed images. Others see ready files only.

- **Headers beyond session** X-Carrier-Id (conditional)
- **Query** limit 1–100 (default 25), cursor
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/loads/00000000-0000-4000-8000-000000000007/images

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000008",
      "position": 1,
      "status": "ready",
      "mime_type": "image/jpeg",
      "size_bytes": 1024
    }
  ],
  "next_cursor": null
}
~~~

### 56 · POST /api/v1/loads/{loadId}/images

Upload one shipment photo. **Access** Customer owning the load.

One decoded JPEG or PNG, at most 5,000,000 bytes. Reject invalid content, re-encode and strip metadata. Store privately. Draft only. Lock parent and reserve one of five slots including pending uploads. Discard orphan bytes if linking fails.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 413, 415, 422, 429, 500, 503
- **Example path** /api/v1/loads/00000000-0000-4000-8000-000000000007/images

**Request** multipart/form-data with one binary file part named file.

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000008",
  "position": 1,
  "status": "ready",
  "mime_type": "image/jpeg",
  "size_bytes": 1024
}
~~~

### 57 · GET /api/v1/loads/{loadId}/images/{imageId}

Download an authorized load image. **Access** Owner, eligible carrier or winning carrier.

Verify parent relationship and current eligibility on each read. Return private no-store content.

- **Headers beyond session** X-Carrier-Id (conditional)
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/loads/00000000-0000-4000-8000-000000000007/images/00000000-0000-4000-8000-000000000008

**Request** —

**Response 200** Binary JPEG or PNG.

### 58 · DELETE /api/v1/loads/{loadId}/images/{imageId}

Discard a draft photo. **Access** Customer owning the load.

Draft only. Release slot and queue object cleanup.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/loads/00000000-0000-4000-8000-000000000007/images/00000000-0000-4000-8000-000000000008

**Request** —

**Response 204** No body.

## Quotations and acceptance

> Revision 0007 implements operations 59–64. New submissions and revisions require estimated_pickup and estimated_delivery with UTC offsets. Currency defaults to PKR. See [the current examples and sort options](../../../backend/OFFERS.md). Revision 0008 implements acceptance and booking operations. See [the running API guide](../../../backend/BOOKINGS.md) for current payloads. The implementation adds payment_mode=offline_direct, limits shared terms to structured shipment and quotation fields and restricts arrangement summaries to three options.

### 59 · GET /api/v1/loads/{loadId}/offers

Compare quotations. **Access** Customer owning the load.

Only the customer can compare all quotes. Sort by price_pkr ascending then ID for this collection.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, status=submitted
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/loads/00000000-0000-4000-8000-000000000007/offers

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000009",
      "load_id": "00000000-0000-4000-8000-000000000007",
      "carrier_id": "00000000-0000-4000-8000-000000000016",
      "carrier_name": "Demo Logistics",
      "price_pkr": "100.00",
      "currency": "PKR",
      "estimated_pickup": "2032-03-11T11:00:00+05:00",
      "estimated_delivery": "2032-03-11T17:00:00+05:00",
      "message": "Fictional test offer only",
      "revision": 1,
      "status": "submitted",
      "created_at": "2032-03-11T10:00:00+05:00"
    }
  ],
  "next_cursor": null
}
~~~

### 60 · GET /api/v1/offers

List my carrier quotes. **Access** Transporter acting personally or with a company bidding mandate.

Never show competing offers.

- **Headers beyond session** X-Carrier-Id
- **Query** limit 1–100 (default 25), cursor, status=submitted, load_id=00000000-0000-4000-8000-000000000007
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000009",
      "load_id": "00000000-0000-4000-8000-000000000007",
      "carrier_id": "00000000-0000-4000-8000-000000000016",
      "carrier_name": "Demo Logistics",
      "price_pkr": "100.00",
      "currency": "PKR",
      "estimated_pickup": "2032-03-11T11:00:00+05:00",
      "estimated_delivery": "2032-03-11T17:00:00+05:00",
      "message": "Fictional test offer only",
      "revision": 1,
      "status": "submitted",
      "created_at": "2032-03-11T10:00:00+05:00"
    }
  ],
  "next_cursor": null
}
~~~

### 61 · POST /api/v1/loads/{loadId}/offers

Submit quotation. **Access** Transporter acting personally or with a company bidding mandate.

Lock open load, recheck expiry, active carrier, mandate, availability, actual kg and category. Reject self-bidding in all roles. Positive PKR only. One active offer per carrier. No vehicle is reserved.

- **Headers beyond session** Idempotency-Key, X-Carrier-Id
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/loads/00000000-0000-4000-8000-000000000007/offers

**Request** 

~~~json
{
  "price_pkr": "100.00",
  "currency": "PKR",
  "estimated_pickup": "2032-03-11T11:00:00+05:00",
  "estimated_delivery": "2032-03-11T17:00:00+05:00",
  "message": "Fictional test offer only"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000009",
  "load_id": "00000000-0000-4000-8000-000000000007",
  "carrier_id": "00000000-0000-4000-8000-000000000016",
  "carrier_name": "Demo Logistics",
  "price_pkr": "100.00",
  "currency": "PKR",
  "estimated_pickup": "2032-03-11T11:00:00+05:00",
  "estimated_delivery": "2032-03-11T17:00:00+05:00",
  "message": "Fictional test offer only",
  "revision": 1,
  "status": "submitted",
  "created_at": "2032-03-11T10:00:00+05:00"
}
~~~

### 62 · GET /api/v1/offers/{offerId}

Inspect a quotation. **Access** Load owner or submitting carrier.

Verify party and preserve historical revisions.

- **Headers beyond session** X-Carrier-Id (conditional)
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/offers/00000000-0000-4000-8000-000000000009

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000009",
  "load_id": "00000000-0000-4000-8000-000000000007",
  "carrier_id": "00000000-0000-4000-8000-000000000016",
  "carrier_name": "Demo Logistics",
  "price_pkr": "100.00",
  "currency": "PKR",
  "estimated_pickup": "2032-03-11T11:00:00+05:00",
  "estimated_delivery": "2032-03-11T17:00:00+05:00",
  "message": "Fictional test offer only",
  "revision": 1,
  "status": "submitted",
  "created_at": "2032-03-11T10:00:00+05:00"
}
~~~

### 63 · POST /api/v1/offers/{offerId}/revisions

Replace a submitted quote. **Access** Transporter acting personally or with a company bidding mandate.

Lock open load, recheck expiry, active carrier, mandate, availability, actual kg and category. Reject self-bidding in all roles. Positive PKR only. Supersede previous row and create a new offer ID. Reject a stale revision.

- **Headers beyond session** Idempotency-Key, X-Carrier-Id
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/offers/00000000-0000-4000-8000-000000000009/revisions

**Request** 

~~~json
{
  "expected_revision": 1,
  "price_pkr": "100.00",
  "currency": "PKR",
  "estimated_pickup": "2032-03-11T11:00:00+05:00",
  "estimated_delivery": "2032-03-11T17:00:00+05:00",
  "message": "Fictional test offer only"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000090",
  "load_id": "00000000-0000-4000-8000-000000000007",
  "carrier_id": "00000000-0000-4000-8000-000000000016",
  "carrier_name": "Demo Logistics",
  "price_pkr": "100.00",
  "currency": "PKR",
  "estimated_pickup": "2032-03-11T11:00:00+05:00",
  "estimated_delivery": "2032-03-11T17:00:00+05:00",
  "message": "Fictional test offer only",
  "revision": 2,
  "status": "submitted",
  "created_at": "2032-03-11T10:00:00+05:00"
}
~~~

### 64 · POST /api/v1/offers/{offerId}/withdraw

Withdraw a quote. **Access** Transporter acting personally or with a company bidding mandate.

Own current submitted offer on an open load only.

- **Headers beyond session** Idempotency-Key, X-Carrier-Id
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/offers/00000000-0000-4000-8000-000000000009/withdraw

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000009",
  "status": "withdrawn"
}
~~~

### 65 · POST /api/v1/offers/{offerId}/accept

Accept exactly one offer and create booking. **Access** Customer owning the load.

Require explicit confirmation. Lock shipment and current offers. Verify offer belongs to that load, ownership, price, version, expiry and carrier eligibility. Freeze server terms, close competitors and load, write booking, audit, outbox and retry record in one transaction.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503 · 409 OFFER_STALE or LOAD_ALREADY_BOOKED. Replay of the same successful key returns the original 201.
- **Example path** /api/v1/offers/00000000-0000-4000-8000-000000000009/accept

**Request** 

~~~json
{
  "load_id": "00000000-0000-4000-8000-000000000007",
  "expected_revision": 1,
  "expected_price_pkr": "100.00"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000010",
  "load_id": "00000000-0000-4000-8000-000000000007",
  "offer_id": "00000000-0000-4000-8000-000000000009",
  "carrier_id": "00000000-0000-4000-8000-000000000016",
  "agreed_pkr": "100.00",
  "terms": {
    "pickup_id": "00000000-0000-4000-8000-000000000030",
    "destination_id": "00000000-0000-4000-8000-000000000031",
    "pickup_date": "2032-03-11",
    "goods_type": "Demo cartons",
    "weight_kg": "4000.000",
    "category_id": "00000000-0000-4000-8000-000000000004",
    "notes": "Synthetic cargo only",
    "budget_pkr": "100.00"
  },
  "status": "confirmed",
  "arrangement": "unarranged",
  "cancellation": "none"
}
~~~

## Bookings and direct arrangements

### 66 · GET /api/v1/bookings

List bookings for acting party. **Access** Customer or authorized winning Transporter.

Without carrier header return only customer-owned rows. With it return only that carrier’s bookings.

- **Headers beyond session** X-Carrier-Id (conditional)
- **Query** limit 1–100 (default 25), cursor, status=confirmed, load_id=00000000-0000-4000-8000-000000000007
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000010",
      "load_id": "00000000-0000-4000-8000-000000000007",
      "offer_id": "00000000-0000-4000-8000-000000000009",
      "carrier_id": "00000000-0000-4000-8000-000000000016",
      "agreed_pkr": "100.00",
      "terms": {
        "pickup_id": "00000000-0000-4000-8000-000000000030",
        "destination_id": "00000000-0000-4000-8000-000000000031",
        "pickup_date": "2032-03-11",
        "goods_type": "Demo cartons",
        "weight_kg": "4000.000",
        "category_id": "00000000-0000-4000-8000-000000000004",
        "notes": "Synthetic cargo only",
        "budget_pkr": "100.00"
      },
      "status": "confirmed",
      "arrangement": "unarranged",
      "cancellation": "none"
    }
  ],
  "next_cursor": null
}
~~~

### 67 · GET /api/v1/bookings/{bookingId}

Read agreed terms and public progress. **Access** Customer or authorized winning Transporter.

Only the two parties. Exclude assignment, costs, private notes and staff.

- **Headers beyond session** X-Carrier-Id (conditional)
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/bookings/00000000-0000-4000-8000-000000000010

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000010",
  "load_id": "00000000-0000-4000-8000-000000000007",
  "offer_id": "00000000-0000-4000-8000-000000000009",
  "carrier_id": "00000000-0000-4000-8000-000000000016",
  "agreed_pkr": "100.00",
  "terms": {
    "pickup_id": "00000000-0000-4000-8000-000000000030",
    "destination_id": "00000000-0000-4000-8000-000000000031",
    "pickup_date": "2032-03-11",
    "goods_type": "Demo cartons",
    "weight_kg": "4000.000",
    "category_id": "00000000-0000-4000-8000-000000000004",
    "notes": "Synthetic cargo only",
    "budget_pkr": "100.00"
  },
  "status": "confirmed",
  "arrangement": "unarranged",
  "cancellation": "none"
}
~~~

### 68 · GET /api/v1/bookings/{bookingId}/events

Read booking history. **Access** Customer or authorized winning Transporter.

Only permitted summaries. Sort by seq ascending.

- **Headers beyond session** X-Carrier-Id (conditional)
- **Query** limit 1–100 (default 25), cursor, track=arrangement
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/bookings/00000000-0000-4000-8000-000000000010/events

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000035",
      "seq": 1,
      "party": "customer",
      "track": "arrangement",
      "event": "proposed",
      "created_at": "2032-03-11T10:00:00+05:00",
      "summary": "Demo proposal"
    }
  ],
  "next_cursor": null
}
~~~

### 69 · POST /api/v1/bookings/{bookingId}/arrangements

Record a direct payment arrangement event. **Access** Customer or authorized winning Transporter.

Only propose when unarranged. Only the opposite party may agree or reject a pending proposal. Rejection resets to unarranged. No payment credentials or money transfer.

- **Headers beyond session** Idempotency-Key, X-Carrier-Id (conditional)
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/bookings/00000000-0000-4000-8000-000000000010/arrangements

**Request** 

~~~json
{
  "event": "proposed",
  "summary": "Synthetic direct arrangement"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000035",
  "seq": 1,
  "party": "customer",
  "track": "arrangement",
  "event": "proposed",
  "created_at": "2032-03-11T10:00:00+05:00",
  "summary": "Demo proposal"
}
~~~

### 70 · POST /api/v1/bookings/{bookingId}/cancellation

Request or resolve cancellation. **Access** Customer or authorized winning Transporter.

Only before pickup or individual departure. A pending request blocks service start. Only the opposite party may resolve. Approval cancels linked work and releases reservations atomically. Rejection restores previous state.

- **Headers beyond session** Idempotency-Key, X-Carrier-Id (conditional)
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/bookings/00000000-0000-4000-8000-000000000010/cancellation

**Request** 

~~~json
{
  "event": "requested",
  "reason": "Synthetic review note"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000010",
  "load_id": "00000000-0000-4000-8000-000000000007",
  "offer_id": "00000000-0000-4000-8000-000000000009",
  "carrier_id": "00000000-0000-4000-8000-000000000016",
  "agreed_pkr": "100.00",
  "terms": {
    "pickup_id": "00000000-0000-4000-8000-000000000030",
    "destination_id": "00000000-0000-4000-8000-000000000031",
    "pickup_date": "2032-03-11",
    "goods_type": "Demo cartons",
    "weight_kg": "4000.000",
    "category_id": "00000000-0000-4000-8000-000000000004",
    "notes": "Synthetic cargo only",
    "budget_pkr": "100.00"
  },
  "status": "confirmed",
  "arrangement": "unarranged",
  "cancellation": "requested"
}
~~~

### 71 · POST /api/v1/bookings/{bookingId}/personal-service

Schedule individual fulfilment. **Access** Winning personal Transporter.

Confirmed personal booking only. Validate owner, category, kg, dates and non-overlap. Never create company trips.

- **Headers beyond session** Idempotency-Key, X-Carrier-Id
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/bookings/00000000-0000-4000-8000-000000000010/personal-service

**Request** 

~~~json
{
  "vehicle_id": "00000000-0000-4000-8000-000000000005",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000010",
  "load_id": "00000000-0000-4000-8000-000000000007",
  "offer_id": "00000000-0000-4000-8000-000000000009",
  "carrier_id": "00000000-0000-4000-8000-000000000016",
  "agreed_pkr": "100.00",
  "terms": {
    "pickup_id": "00000000-0000-4000-8000-000000000030",
    "destination_id": "00000000-0000-4000-8000-000000000031",
    "pickup_date": "2032-03-11",
    "goods_type": "Demo cartons",
    "weight_kg": "4000.000",
    "category_id": "00000000-0000-4000-8000-000000000004",
    "notes": "Synthetic cargo only",
    "budget_pkr": "100.00"
  },
  "status": "scheduled",
  "arrangement": "unarranged",
  "cancellation": "none"
}
~~~

### 72 · POST /api/v1/bookings/{bookingId}/progress

Report individual service progress. **Access** Winning personal Transporter.

Scheduled before transit, transit before delivery. Delay keeps current state. No pending cancellation. Company progress comes from trip events.

- **Headers beyond session** Idempotency-Key, X-Carrier-Id
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/bookings/00000000-0000-4000-8000-000000000010/progress

**Request** 

~~~json
{
  "event": "in_transit",
  "summary": "Demo progress"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000010",
  "load_id": "00000000-0000-4000-8000-000000000007",
  "offer_id": "00000000-0000-4000-8000-000000000009",
  "carrier_id": "00000000-0000-4000-8000-000000000016",
  "agreed_pkr": "100.00",
  "terms": {
    "pickup_id": "00000000-0000-4000-8000-000000000030",
    "destination_id": "00000000-0000-4000-8000-000000000031",
    "pickup_date": "2032-03-11",
    "goods_type": "Demo cartons",
    "weight_kg": "4000.000",
    "category_id": "00000000-0000-4000-8000-000000000004",
    "notes": "Synthetic cargo only",
    "budget_pkr": "100.00"
  },
  "status": "in_transit",
  "arrangement": "unarranged",
  "cancellation": "none"
}
~~~

## Private jobs, dispatch and assignments

> Revision 0009 adds [driver trip detail, internal cancellation and delivery metadata](../../../backend/TRIPS.md). Send pickup_started after acknowledgement and before picked_up. The issue_reported event leaves the operational stage unchanged. See the running Swagger schema for the complete payloads.

### 73 · GET /api/v1/companies/{companyId}/jobs

List internal jobs. **Access** Fleet Owner or Dispatcher.

Never publish to marketplace.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, status=open, pickup_date=2032-03-11
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/jobs

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000017",
      "pickup_id": "00000000-0000-4000-8000-000000000030",
      "destination_id": "00000000-0000-4000-8000-000000000031",
      "pickup_date": "2032-03-11",
      "category_id": "00000000-0000-4000-8000-000000000004",
      "goods_type": "Demo goods",
      "weight_kg": "4000.000",
      "revenue_pkr": "100.00",
      "status": "open"
    }
  ],
  "next_cursor": null
}
~~~

### 74 · POST /api/v1/companies/{companyId}/jobs

Create internal job. **Access** Fleet Owner or Dispatcher.

Distinct active endpoints, active category and positive kg. Unknown revenue stays absent.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/jobs

**Request** 

~~~json
{
  "pickup_id": "00000000-0000-4000-8000-000000000030",
  "destination_id": "00000000-0000-4000-8000-000000000031",
  "pickup_date": "2032-03-11",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "goods_type": "Demo goods",
  "weight_kg": "4000.000",
  "revenue_pkr": "100.00"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000017",
  "pickup_id": "00000000-0000-4000-8000-000000000030",
  "destination_id": "00000000-0000-4000-8000-000000000031",
  "pickup_date": "2032-03-11",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "goods_type": "Demo goods",
  "weight_kg": "4000.000",
  "revenue_pkr": "100.00",
  "status": "open"
}
~~~

### 75 · GET /api/v1/companies/{companyId}/trips

List private trips. **Access** Fleet Owner or Dispatcher.

Scope first. Window filters use overlap. Filter assigned resources by active reservation.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, status=planned, from=2032-03-11T10:00:00+05:00, to=2032-03-11T18:00:00+05:00, driver_id=00000000-0000-4000-8000-000000000006, vehicle_id=00000000-0000-4000-8000-000000000005
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/trips

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000011",
      "company_id": "00000000-0000-4000-8000-000000000002",
      "booking_id": "00000000-0000-4000-8000-000000000010",
      "start_at": "2032-03-11T10:00:00+05:00",
      "end_at": "2032-03-11T18:00:00+05:00",
      "status": "planned"
    }
  ],
  "next_cursor": null
}
~~~

### 76 · POST /api/v1/companies/{companyId}/trips

Plan a trip. **Access** Fleet Owner or Dispatcher.

Exactly one of booking_id or internal_job_id. Require confirmed winning company or open internal job. Lock source, reject duplicates. Start must match pickup date.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/trips

**Request** 

~~~json
{
  "booking_id": "00000000-0000-4000-8000-000000000010",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000011",
  "company_id": "00000000-0000-4000-8000-000000000002",
  "booking_id": "00000000-0000-4000-8000-000000000010",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "status": "planned"
}
~~~

### 77 · GET /api/v1/companies/{companyId}/trips/{tripId}

Read trip plan. **Access** Fleet Owner or Dispatcher.

Check linked private job or winning booking belongs to company.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/trips/00000000-0000-4000-8000-000000000011

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000011",
  "company_id": "00000000-0000-4000-8000-000000000002",
  "booking_id": "00000000-0000-4000-8000-000000000010",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "status": "planned"
}
~~~

### 78 · PATCH /api/v1/companies/{companyId}/trips/{tripId}

Reschedule unassigned trip. **Access** Fleet Owner or Dispatcher.

Planned state only. Recheck pickup date and source. Use reassignment for a reserved window.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/trips/00000000-0000-4000-8000-000000000011

**Request** 

~~~json
{
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000011",
  "company_id": "00000000-0000-4000-8000-000000000002",
  "booking_id": "00000000-0000-4000-8000-000000000010",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "status": "planned"
}
~~~

### 79 · GET /api/v1/companies/{companyId}/assignments

List reservations. **Access** Fleet Owner or Dispatcher.

Filter this company only.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, status=reserved, trip_id=00000000-0000-4000-8000-000000000011, vehicle_id=00000000-0000-4000-8000-000000000005, driver_id=00000000-0000-4000-8000-000000000006
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/assignments

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000012",
      "trip_id": "00000000-0000-4000-8000-000000000011",
      "vehicle_id": "00000000-0000-4000-8000-000000000005",
      "driver_id": "00000000-0000-4000-8000-000000000006",
      "start_at": "2032-03-11T10:00:00+05:00",
      "end_at": "2032-03-11T18:00:00+05:00",
      "status": "reserved"
    }
  ],
  "next_cursor": null
}
~~~

### 80 · POST /api/v1/companies/{companyId}/trips/{tripId}/assignments

Reserve a vehicle and driver. **Access** Fleet Owner or Dispatcher.

Lock trip, truck and driver. Recheck actual capacity, type, declared dates, blocks, membership and no overlaps. One active pair per trip. Reject stale plans, pickup conflicts and unfinished departures. Window must match planned trip. Notify driver after commit.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/trips/00000000-0000-4000-8000-000000000011/assignments

**Request** 

~~~json
{
  "vehicle_id": "00000000-0000-4000-8000-000000000005",
  "driver_id": "00000000-0000-4000-8000-000000000006",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000012",
  "trip_id": "00000000-0000-4000-8000-000000000011",
  "vehicle_id": "00000000-0000-4000-8000-000000000005",
  "driver_id": "00000000-0000-4000-8000-000000000006",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "status": "reserved"
}
~~~

### 81 · POST /api/v1/companies/{companyId}/assignments/{assignmentId}/replacements

Replace active reservation. **Access** Fleet Owner or Dispatcher.

Lock trip, truck and driver. Recheck actual capacity, type, declared dates, blocks, membership and no overlaps. One active pair per trip. Reject stale plans, pickup conflicts and unfinished departures. Before pickup only. Release previous row, synchronize trip window and reserve new pair atomically. Notify both drivers.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/assignments/00000000-0000-4000-8000-000000000012/replacements

**Request** 

~~~json
{
  "vehicle_id": "00000000-0000-4000-8000-000000000005",
  "driver_id": "00000000-0000-4000-8000-000000000006",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "reason": "Synthetic review note"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000080",
  "trip_id": "00000000-0000-4000-8000-000000000011",
  "vehicle_id": "00000000-0000-4000-8000-000000000005",
  "driver_id": "00000000-0000-4000-8000-000000000006",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "status": "reserved"
}
~~~

### 82 · GET /api/v1/companies/{companyId}/my-assignments

See my driving work. **Access** Driver.

Only current user’s driver link. No company roster or margin.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, status=reserved
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/my-assignments

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "assignment_id": "00000000-0000-4000-8000-000000000012",
      "trip_id": "00000000-0000-4000-8000-000000000011",
      "registration": "DEMO-000",
      "pickup_id": "00000000-0000-4000-8000-000000000030",
      "destination_id": "00000000-0000-4000-8000-000000000031",
      "goods_type": "Demo cartons",
      "weight_kg": "4000.000",
      "start_at": "2032-03-11T10:00:00+05:00",
      "end_at": "2032-03-11T18:00:00+05:00",
      "status": "reserved"
    }
  ],
  "next_cursor": null
}
~~~

### 83 · POST /api/v1/companies/{companyId}/assignments/{assignmentId}/acknowledge

Acknowledge assignment. **Access** Assigned Driver.

Must still own an active reserved assignment. Update trip and assignment together.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/assignments/00000000-0000-4000-8000-000000000012/acknowledge

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000012",
  "trip_id": "00000000-0000-4000-8000-000000000011",
  "vehicle_id": "00000000-0000-4000-8000-000000000005",
  "driver_id": "00000000-0000-4000-8000-000000000006",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "status": "acknowledged"
}
~~~

### 84 · GET /api/v1/companies/{companyId}/trips/{tripId}/events

Read private operational history. **Access** Fleet Owner or Dispatcher.

Chronological by occurred_at then ID. Never copy private notes into customer progress.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/trips/00000000-0000-4000-8000-000000000011/events

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000041",
      "trip_id": "00000000-0000-4000-8000-000000000011",
      "event": "planned",
      "occurred_at": "2032-03-11T10:00:00+05:00",
      "notes": "Demo update"
    }
  ],
  "next_cursor": null
}
~~~

### 85 · POST /api/v1/companies/{companyId}/trips/{tripId}/events

Record driver milestone. **Access** Assigned Driver.

Only assigned driver. Enforce acknowledgment, pickup, transit then delivery. Delay is state-neutral. Reject out-of-order or future events and pending cancellation. Update booking projection if linked.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/trips/00000000-0000-4000-8000-000000000011/events

**Request** 

~~~json
{
  "event": "picked_up",
  "occurred_at": "2032-03-11T10:00:00+05:00",
  "notes": "Demo update"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000041",
  "trip_id": "00000000-0000-4000-8000-000000000011",
  "event": "picked_up",
  "occurred_at": "2032-03-11T10:00:00+05:00",
  "notes": "Demo update"
}
~~~

### 86 · POST /api/v1/companies/{companyId}/trips/{tripId}/close

Close delivered trip. **Access** Fleet Owner or Dispatcher.

Require owner certification, known revenue and no pending costs. Preserve audit and original estimates.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/trips/00000000-0000-4000-8000-000000000011/close

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000011",
  "company_id": "00000000-0000-4000-8000-000000000002",
  "booking_id": "00000000-0000-4000-8000-000000000010",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "status": "closed"
}
~~~

### 87 · POST /api/v1/companies/{companyId}/trips/{tripId}/reopen

Reopen closed financial review. **Access** Fleet Owner.

Require audited explanation. Invalidate certification. Never reverse customer delivery.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/trips/00000000-0000-4000-8000-000000000011/reopen

**Request** 

~~~json
{
  "reason": "Synthetic review note"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000011",
  "company_id": "00000000-0000-4000-8000-000000000002",
  "booking_id": "00000000-0000-4000-8000-000000000010",
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "status": "delivered"
}
~~~

## Expenses and fleet dashboard

> Revision 0010 implements expense operations 88–92 and fleet profit 95. See [expense reporting](../../../backend/EXPENSES.md) for receipt metadata, lodging, revision history and the additional owner endpoint GET /api/v1/companies/{company_id}/trips/{trip_id}/profit. Fleet totals are null when no finalized trips qualify.

### 88 · GET /api/v1/companies/{companyId}/expenses

Review itemized expenses. **Access** Fleet Owner or Dispatcher or Driver.

Driver sees only own submissions on assigned work. Never disclose profit to drivers.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, trip_id=00000000-0000-4000-8000-000000000011, kind=fuel, status=pending, from=2032-03-11, to=2032-03-12
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/expenses

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000013",
      "trip_id": "00000000-0000-4000-8000-000000000011",
      "kind": "fuel",
      "amount_pkr": "20.00",
      "incurred_on": "2032-03-11",
      "status": "pending"
    }
  ],
  "next_cursor": null
}
~~~

### 89 · POST /api/v1/companies/{companyId}/trips/{tripId}/expenses

Submit trip cost. **Access** Fleet Owner or Dispatcher or Assigned Driver.

Positive amount. Actual date cannot be future. Block closed trips. Invalidate prior certification.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/trips/00000000-0000-4000-8000-000000000011/expenses

**Request** 

~~~json
{
  "kind": "fuel",
  "amount_pkr": "20.00",
  "incurred_on": "2032-03-11"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000013",
  "trip_id": "00000000-0000-4000-8000-000000000011",
  "kind": "fuel",
  "amount_pkr": "20.00",
  "incurred_on": "2032-03-11",
  "status": "pending"
}
~~~

### 90 · GET /api/v1/companies/{companyId}/expenses/{expenseId}

Read cost record. **Access** Fleet Owner or Dispatcher or submitting Driver.

Verify linked trip, scope and driver authorship.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/expenses/00000000-0000-4000-8000-000000000013

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000013",
  "trip_id": "00000000-0000-4000-8000-000000000011",
  "kind": "fuel",
  "amount_pkr": "20.00",
  "incurred_on": "2032-03-11",
  "status": "pending"
}
~~~

### 91 · POST /api/v1/companies/{companyId}/expenses/{expenseId}/corrections

Create corrected revision. **Access** Fleet Owner or Dispatcher or submitting Driver.

Replace current revision on open financial review. Mark original superseded, preserve its decision and clear certification.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/expenses/00000000-0000-4000-8000-000000000013/corrections

**Request** 

~~~json
{
  "kind": "fuel",
  "amount_pkr": "20.00",
  "incurred_on": "2032-03-11",
  "reason": "Synthetic review note"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000081",
  "trip_id": "00000000-0000-4000-8000-000000000011",
  "kind": "fuel",
  "amount_pkr": "20.00",
  "incurred_on": "2032-03-11",
  "status": "pending"
}
~~~

### 92 · POST /api/v1/companies/{companyId}/expenses/{expenseId}/decision

Decide a pending cost. **Access** Fleet Owner.

Owner only. Require pending entry and a recorded reason. Recheck trip is not closed.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/expenses/00000000-0000-4000-8000-000000000013/decision

**Request** 

~~~json
{
  "decision": "approved",
  "reason": "Synthetic review note"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000013",
  "trip_id": "00000000-0000-4000-8000-000000000011",
  "kind": "fuel",
  "amount_pkr": "20.00",
  "incurred_on": "2032-03-11",
  "status": "approved"
}
~~~

### 93 · POST /api/v1/companies/{companyId}/trips/{tripId}/certify

Certify expense completeness. **Access** Fleet Owner.

Delivered only. Resolve pending costs and confirm completeness even if no costs recorded.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/trips/00000000-0000-4000-8000-000000000011/certify

**Request** —

**Response 200** 

~~~json
{
  "trip_id": "00000000-0000-4000-8000-000000000011",
  "certified_at": "2032-03-11T10:00:00+05:00"
}
~~~

### 94 · GET /api/v1/companies/{companyId}/fleet/dashboard

Read operational dashboard. **Access** Fleet Owner or Dispatcher.

Snapshot counts for this workspace only. No financial fields.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/fleet/dashboard

**Request** —

**Response 200** 

~~~json
{
  "available_trucks": 2,
  "active_trips": 1,
  "unassigned_jobs": 1
}
~~~

### 95 · GET /api/v1/companies/{companyId}/fleet/profit

Read finalized financial totals. **Access** Fleet Owner.

Aggregate closed trips by delivery date. Count incomplete records separately. Avoid duplicated expenses on joins. No pagination for a single aggregate.

- **Headers beyond session** None
- **Query** from=2032-03-11, to=2032-03-12, vehicle_id=00000000-0000-4000-8000-000000000005, driver_id=00000000-0000-4000-8000-000000000006
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/fleet/profit

**Request** —

**Response 200** 

~~~json
{
  "revenue_pkr": "100.00",
  "expenses_pkr": "20.00",
  "profit_pkr": "80.00",
  "incomplete_count": 1
}
~~~

## Planning and estimates

### 96 · POST /api/v1/companies/{companyId}/ai/matching

Rank candidate pairs. **Access** Fleet Owner or Dispatcher.

One planned trip, up to 20 pairs. Recompute on every request including retries. Missing travel duration excludes a lane. Missing approach distance on any feasible truck uses capacity-only ranking for all pairs. Scores are heuristic points out of 100. Empty results return 200. No reservation.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/ai/matching

**Request** 

~~~json
{
  "trip_id": "00000000-0000-4000-8000-000000000011"
}
~~~

**Response 200** 

~~~json
{
  "basis": "capacity_only",
  "candidates": [
    {
      "utilization": 0.8,
      "empty_km": null,
      "route_source": "missing",
      "score": 80,
      "vehicle_id": "00000000-0000-4000-8000-000000000005",
      "driver_id": "00000000-0000-4000-8000-000000000006",
      "reasons": [
        "Synthetic capacity-only example"
      ],
      "rank": 1,
      "features": {
        "capacity": 0.8,
        "proximity": null,
        "route": 0.5,
        "category": 1,
        "availability": 1
      }
    }
  ],
  "exclusions": [
    "Demo resource unavailable"
  ],
  "reservation_created": "no",
  "checked_at": "2030-01-01T00:00:00Z"
}
~~~

### 97 · POST /api/v1/companies/{companyId}/ai/profit-estimate

Estimate one trip margin. **Access** Fleet Owner.

Derive revenue from authorized source. Require all six cost assumptions explicitly, including any zero. Missing revenue yields incomplete, never assume zero. Negative profit is valid.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/ai/profit-estimate

**Request** 

~~~json
{
  "trip_id": "00000000-0000-4000-8000-000000000011",
  "vehicle_id": "00000000-0000-4000-8000-000000000005",
  "costs_pkr": {
    "fuel": "10.00",
    "driver": "5.00",
    "tolls": "1.00",
    "maintenance": "1.00",
    "handling": "2.00",
    "empty_return": "1.00"
  }
}
~~~

**Response 200** 

~~~json
{
  "status": "estimated",
  "revenue_pkr": "100.00",
  "expenses_pkr": "20.00",
  "profit_pkr": "80.00"
}
~~~

### 98 · POST /api/v1/companies/{companyId}/ai/plans

Queue a bounded assignment plan. **Access** Fleet Owner or Dispatcher.

One company, distinct planned trips, sufficient travel and cost inputs. No reservations. Preserve commitments. Return 422 for missing required inputs.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/ai/plans

**Request** 

~~~json
{
  "start_at": "2032-03-11T10:00:00+05:00",
  "end_at": "2032-03-11T18:00:00+05:00",
  "trip_ids": [
    "00000000-0000-4000-8000-000000000011"
  ]
}
~~~

**Response 202** 

~~~json
{
  "run_id": "00000000-0000-4000-8000-000000000020",
  "status": "queued"
}
~~~

### 99 · GET /api/v1/companies/{companyId}/ai/plans/{runId}

Poll optimization status. **Access** Fleet Owner or Dispatcher.

Only the requested company. Suggestions and unassigned IDs present on completed runs. Distinguish timed_out from infeasible. No financial details. Never auto-assign.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/companies/00000000-0000-4000-8000-000000000002/ai/plans/00000000-0000-4000-8000-000000000020

**Request** —

**Response 200** 

~~~json
{
  "run_id": "00000000-0000-4000-8000-000000000020",
  "status": "feasible",
  "suggestions": [
    {
      "trip_id": "00000000-0000-4000-8000-000000000011",
      "vehicle_id": "00000000-0000-4000-8000-000000000005",
      "driver_id": "00000000-0000-4000-8000-000000000006"
    }
  ],
  "unassigned_trip_ids": []
}
~~~

### 100 · POST /api/v1/ai/price-estimate

Check indicative freight estimate availability. **Access** Customer or Transporter.

The [optional pricing pipeline](../../../ai-engine/pricing/README.md) validates cities, pickup date, category and weight. Service defaults to standard. HTTP 200 returns unavailable without an amount or estimated with amount_pkr, lower_pkr, upper_pkr, distance_km, distance_source, currency, source, method, model_version and warnings. Synthetic results are fictional. No quote or booking is created.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503

**Request** 

~~~json
{
  "pickup_id": "00000000-0000-4000-8000-000000000030",
  "destination_id": "00000000-0000-4000-8000-000000000031",
  "pickup_date": "2032-03-11",
  "category_id": "00000000-0000-4000-8000-000000000004",
  "weight_kg": "4000.000",
  "goods_type": "Demo cartons"
}
~~~

**Response 200** 

~~~json
{
  "status": "unavailable",
  "reason": "no_validated_model",
  "currency": "PKR"
}
~~~

## Notifications

### 101 · GET /api/v1/notifications

Read my inbox. **Access** Signed-in user.

Personal scope by default. Optional company_id selects that active membership only. Recheck recipients on read. An inaccessible company returns 404.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, unread=true, company_id=00000000-0000-4000-8000-000000000002
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000014",
      "event_type": "trip.in_transit",
      "message": "Demo shipment updated",
      "created_at": "2032-03-11T10:00:00+05:00",
      "read_at": null
    }
  ],
  "next_cursor": null
}
~~~

### 102 · POST /api/v1/notifications/{notificationId}/read

Mark one notice read. **Access** Signed-in user.

Only recipient. Preserve first read timestamp and verify any linked membership.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 422, 429, 500, 503
- **Example path** /api/v1/notifications/00000000-0000-4000-8000-000000000014/read

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000014",
  "event_type": "trip.in_transit",
  "message": "Demo shipment updated",
  "created_at": "2032-03-11T10:00:00+05:00",
  "read_at": "2032-03-11T10:00:00+05:00"
}
~~~

## Verification and moderation

### 103 · POST /api/v1/verifications

Request manual profile review. **Access** Personal Transporter or Fleet Owner.

One pending request per subject. Only own profile or owned company. Submit only display identity and statement, no banking details or private fleet attachments.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503

**Request** 

~~~json
{
  "subject_type": "transporter",
  "statement": "Demo identity statement"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000015",
  "subject_type": "transporter",
  "display_name": "Synthetic applicant",
  "statement": "Demo identity statement",
  "status": "pending",
  "submitted_at": "2032-03-11T10:00:00+05:00"
}
~~~

### 104 · GET /api/v1/verifications

Track submitted reviews. **Access** Personal Transporter or Fleet Owner.

Only my submissions. Recheck company membership.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, status=pending
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000015",
      "subject_type": "transporter",
      "display_name": "Synthetic applicant",
      "statement": "Demo identity statement",
      "status": "pending",
      "submitted_at": "2032-03-11T10:00:00+05:00"
    }
  ],
  "next_cursor": null
}
~~~

### 105 · GET /api/v1/admin/verifications

List submitted verification cases. **Access** Admin.

Only submitted identity statements. No staff, driver, vehicle, cost or private file access.

- **Headers beyond session** None
- **Query** limit 1–100 (default 25), cursor, status=pending, subject_type=company
- **Common errors** 400, 401, 403, 422, 429, 500, 503

**Request** —

**Response 200** 

~~~json
{
  "items": [
    {
      "id": "00000000-0000-4000-8000-000000000015",
      "subject_type": "transporter",
      "display_name": "Synthetic applicant",
      "statement": "Demo identity statement",
      "status": "pending",
      "submitted_at": "2032-03-11T10:00:00+05:00"
    }
  ],
  "next_cursor": null
}
~~~

### 106 · GET /api/v1/admin/verifications/{verificationId}

Inspect submitted case. **Access** Admin.

Only the review snapshot. Never join private fleet data.

- **Headers beyond session** None
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 422, 429, 500, 503
- **Example path** /api/v1/admin/verifications/00000000-0000-4000-8000-000000000015

**Request** —

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000015",
  "subject_type": "transporter",
  "display_name": "Synthetic applicant",
  "statement": "Demo identity statement",
  "status": "pending",
  "submitted_at": "2032-03-11T10:00:00+05:00"
}
~~~

### 107 · POST /api/v1/admin/verifications/{verificationId}/decision

Approve or reject a profile review. **Access** Admin.

Pending only. Deny self-review. Audit actor, reason and time. Approval never grants permissions.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/admin/verifications/00000000-0000-4000-8000-000000000015/decision

**Request** 

~~~json
{
  "decision": "approved",
  "reason": "Synthetic review note"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000015",
  "subject_type": "transporter",
  "display_name": "Synthetic applicant",
  "statement": "Demo identity statement",
  "status": "approved",
  "submitted_at": "2032-03-11T10:00:00+05:00",
  "decision_reason": "Synthetic review note"
}
~~~

### 108 · POST /api/v1/admin/users/{userId}/status

Suspend or restore account. **Access** Admin.

Reject self-suspension. Revoke sessions on suspension. Audit changes.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/admin/users/00000000-0000-4000-8000-000000000001/status

**Request** 

~~~json
{
  "status": "suspended",
  "reason": "Synthetic review note"
}
~~~

**Response 200** 

~~~json
{
  "user_id": "00000000-0000-4000-8000-000000000001",
  "status": "suspended"
}
~~~

### 109 · POST /api/v1/admin/loads/{loadId}/moderation

Remove a public listing. **Access** Admin.

Open listings only. Close active offers and notify parties. No booking modification.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/admin/loads/00000000-0000-4000-8000-000000000007/moderation

**Request** 

~~~json
{
  "reason": "Synthetic review note"
}
~~~

**Response 200** 

~~~json
{
  "load_id": "00000000-0000-4000-8000-000000000007",
  "status": "cancelled"
}
~~~

### 110 · POST /api/v1/admin/vehicle-categories

Create a category. **Access** Admin.

Require unique normalized label and recorded reason. No default kg.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503

**Request** 

~~~json
{
  "label": "Demo class",
  "reason": "Synthetic review note"
}
~~~

**Response 201** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000004",
  "label": "Demo class",
  "status": "active"
}
~~~

### 111 · POST /api/v1/admin/vehicle-categories/{categoryId}/retire

Retire category. **Access** Admin.

Remove from new selections. Preserve existing agreements and resource history.

- **Headers beyond session** Idempotency-Key
- **Query** None. No pagination.
- **Common errors** 400, 401, 403, 404, 409, 415, 422, 429, 500, 503
- **Example path** /api/v1/admin/vehicle-categories/00000000-0000-4000-8000-000000000004/retire

**Request** 

~~~json
{
  "reason": "Synthetic review note"
}
~~~

**Response 200** 

~~~json
{
  "id": "00000000-0000-4000-8000-000000000004",
  "label": "Mazda",
  "status": "retired"
}
~~~

### 112 · POST /api/v1/routes/estimate

Any authenticated account may request a read-only road estimate. Each endpoint accepts lat/lon or an active location_id. Set geometry to true for optional GeoJSON. See [examples and failure handling](../../../backend/ROUTING.md). HTTP 200 returns available or unavailable with a reason. Reject missing authentication (401), unknown or retired locations (404) and malformed points (422). No pagination.

### 113 · POST /api/v1/companies/{companyId}/ai/optimize

Fleet Owner only. Send a bearer token and Idempotency-Key UUID. Submit up to 100 alternatives for at most 25 planned trips. HTTP 200 compares estimated net PKR with greedy selection and reports missing inputs. No pagination or reservations. Invalid authentication returns 401, unauthorized members 403, inaccessible company or trip 404 and invalid alternatives 422. See [optimizer examples and assumptions](../../../ai-engine/optimization/README.md).

### 114 · POST /api/v1/companies/{companyId}/ai/return-loads

Active company owner or dispatcher with transporter role and company bidding rights. Send bearer and Idempotency-Key UUID. Returns up to 100 independent public freight suggestions for an in-transit or delivered trip. No reservation. See [inputs, limits and errors](../../../backend/RETURNS.md).

### 115 · GET /api/v1/notifications/unread-count

All authenticated users. Without company_id returns the personal unread count. An active company UUID selects that company only. No body or pagination. Example response `{"unread_count":1}`. See [inbox scope and event routing](../../../backend/NOTIFICATIONS.md).

### 116 · POST /api/v1/reports

Signed-in user. Submit or track your own public shipment reports. [Setup, filters and permissions](../../../backend/ADMIN.md).

### 117 · GET /api/v1/reports

Signed-in user. Submit or track your own public shipment reports. [Setup, filters and permissions](../../../backend/ADMIN.md).

### 118 · GET /api/v1/admin/documents

Admin. See the administrative review guide. Review decisions require a reason and are audited. [Setup, filters and permissions](../../../backend/ADMIN.md).

### 119 · GET /api/v1/admin/documents/{case_id}

Admin. See the administrative review guide. Review decisions require a reason and are audited. [Setup, filters and permissions](../../../backend/ADMIN.md).

### 120 · POST /api/v1/admin/documents/{case_id}/decision

Admin. See the administrative review guide. Review decisions require a reason and are audited. [Setup, filters and permissions](../../../backend/ADMIN.md).

### 121 · GET /api/v1/admin/reports

Admin. See the administrative review guide. Review decisions require a reason and are audited. [Setup, filters and permissions](../../../backend/ADMIN.md).

### 122 · GET /api/v1/admin/reports/{case_id}

Admin. See the administrative review guide. Review decisions require a reason and are audited. [Setup, filters and permissions](../../../backend/ADMIN.md).

### 123 · POST /api/v1/admin/reports/{case_id}/decision

Admin. See the administrative review guide. Review decisions require a reason and are audited. [Setup, filters and permissions](../../../backend/ADMIN.md).

### 124 · GET /api/v1/admin/loads

Admin. See the administrative review guide. Review decisions require a reason and are audited. [Setup, filters and permissions](../../../backend/ADMIN.md).

### 125 · GET /api/v1/admin/audit-logs

Admin. See the administrative review guide. Review decisions require a reason and are audited. [Setup, filters and permissions](../../../backend/ADMIN.md).
