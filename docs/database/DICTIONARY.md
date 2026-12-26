# Dispatch AI PostgreSQL data dictionary

[Design and ERD](README.md) · [Executable definitions](schema.sql) · [Verification](verify.sql)

Every table has a generated UUID primary key. Columns marked **yes** under NULL accept SQL NULL. The remaining columns require values or the shown defaults. Inline UNIQUE, table UNIQUE and PK create unique B-tree indexes. Exclusions create GiST indexes. All CREATE INDEX statements here are additional B-trees. PostgreSQL does not automatically index the referencing end of every foreign key. All references use NO ACTION on update and delete. Text choices are exhaustive CHECK lists. No other state column is implied.

**money_pkr** is numeric(16,2), finite and nonnegative. **slot** is a finite nonempty timestamptz range including start and excluding end. See schema.sql for their executable domain checks. Dates use Pakistan local calendar dates. Timestamps denote instants. A foreign key to an optional parent allows zero or one parent, otherwise exactly one. Each parent permits zero to many children unless the child FK is unique, in which case zero to one. Conditional uniqueness applies only to the filtered subset.

## 1 users

A single login for all roles. Disable access on suspension or deletion. Soft delete with deleted_at.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `email` | `text` | no | UNIQUE CHECK (email = lower(btrim(email)) AND email <> '') |
| `full_name` | `text` | no | CHECK (btrim(full_name) <> '') |
| `phone` | `text` | yes | — |
| `password_hash` | `text` | no | — |
| `status` | `text` | no | CHECK (status IN ('active', 'suspended', 'disabled')) |
| `deleted_at` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

Only the inline constraints and their automatic indexes apply.

## 2 user_roles

Global grants. Revoke by timestamp, then insert a fresh grant. Append only. UPDATE and DELETE blocked by trigger.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `user_id` | `uuid` | no | REFERENCES users(id) |
| `role` | `text` | no | CHECK (role IN ('customer', 'transporter', 'admin')) |
| `granted_by` | `uuid` | yes | REFERENCES users(id) |
| `revoked_at` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

```sql

CREATE UNIQUE INDEX user_roles_i1 ON user_roles (user_id,role) WHERE revoked_at IS NULL;
```

## 3 sessions

Store a digest of the refresh credential only. Expiry and revocation determine validity. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `user_id` | `uuid` | no | REFERENCES users(id) |
| `refresh_digest` | `text` | no | UNIQUE |
| `expires_at` | `timestamptz` | no | — |
| `revoked_at` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

```sql
CHECK (expires_at > created_at)
CREATE INDEX sessions_i1 ON sessions (user_id,expires_at);
```

## 4 companies

One legal or operating fleet workspace. Retirement does not erase its history. Soft delete with deleted_at.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `name` | `text` | no | CHECK (btrim(name) <> '') |
| `created_by` | `uuid` | no | REFERENCES users(id) |
| `status` | `text` | no | CHECK (status IN ('active', 'suspended', 'retired')) |
| `deleted_at` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

```sql

CREATE INDEX companies_i1 ON companies (created_by);
```

## 5 company_members

Invite an existing user once per company. Role flags can coexist. Revoke access without erasing the membership. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `user_id` | `uuid` | no | REFERENCES users(id) |
| `is_owner` | `boolean` | no | DEFAULT false |
| `is_dispatcher` | `boolean` | no | DEFAULT false |
| `is_driver` | `boolean` | no | DEFAULT false |
| `can_bid` | `boolean` | no | DEFAULT false |
| `status` | `text` | no | CHECK (status IN ('invited', 'active', 'revoked')) |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
CHECK (is_owner OR is_dispatcher OR is_driver OR can_bid),
UNIQUE (company_id,user_id)
CREATE INDEX company_members_i1 ON company_members (user_id,status);
```

## 6 carriers

One acting bidder per person or company. Company bids also record the actual human actor. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `user_id` | `uuid` | yes | REFERENCES users(id) UNIQUE |
| `company_id` | `uuid` | yes | REFERENCES companies(id) UNIQUE |
| `status` | `text` | no | CHECK (status IN ('active', 'suspended', 'retired')) |

**Table constraints and additional indexes**

```sql
CHECK (num_nonnulls(user_id,company_id)=1),
UNIQUE (company_id,id),
UNIQUE (user_id,id)

```

## 7 vehicle_categories

Configurable labels only. Retire a category instead of changing historical meanings. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `label` | `text` | no | UNIQUE CHECK (btrim(label) <> '') |
| `status` | `text` | no | CHECK (status IN ('active', 'retired')) |

**Table constraints and additional indexes**

Only the inline constraints and their automatic indexes apply.

## 8 locations

Shared city catalog. Never store customer street addresses here. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `province` | `text` | no | — |
| `city` | `text` | no | — |
| `latitude` | `numeric(9,6)` | yes | CHECK (latitude BETWEEN -90 AND 90) |
| `longitude` | `numeric(9,6)` | yes | CHECK (longitude BETWEEN -180 AND 180) |
| `status` | `text` | no | CHECK (status IN ('active', 'retired')) |

**Table constraints and additional indexes**

```sql
UNIQUE (province,city),
CHECK ((latitude IS NULL)=(longitude IS NULL))
CREATE INDEX locations_i1 ON locations (city);
```

## 9 personal_vehicles

Individual transporter vehicles. No company membership is implied. Soft delete with deleted_at.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `user_id` | `uuid` | no | REFERENCES users(id) |
| `category_id` | `uuid` | no | REFERENCES vehicle_categories(id) |
| `registration` | `text` | no | — |
| `capacity_kg` | `numeric(12,3)` | no | CHECK (capacity_kg > 0 AND capacity_kg < 'Infinity') |
| `city_id` | `uuid` | no | REFERENCES locations(id) |
| `available_dates` | `daterange` | no | CHECK (NOT isempty(available_dates)) |
| `status` | `text` | no | CHECK (status IN ('available', 'unavailable', 'retired')) |
| `deleted_at` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

```sql
UNIQUE (user_id,id)
CREATE UNIQUE INDEX personal_vehicles_i1 ON personal_vehicles (user_id,registration) WHERE deleted_at IS NULL;
CREATE INDEX personal_vehicles_i2 ON personal_vehicles (user_id,category_id,status,capacity_kg);
```

## 10 vehicles

Registered company assets. Capacity must come from the actual vehicle record. Soft delete with deleted_at.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `category_id` | `uuid` | no | REFERENCES vehicle_categories(id) |
| `registration` | `text` | no | CHECK (btrim(registration) <> '') |
| `capacity_kg` | `numeric(12,3)` | no | CHECK (capacity_kg > 0 AND capacity_kg < 'Infinity') |
| `city_id` | `uuid` | no | REFERENCES locations(id) |
| `available_dates` | `daterange` | no | CHECK (NOT isempty(available_dates)) |
| `status` | `text` | no | CHECK (status IN ('available', 'unavailable', 'maintenance', 'retired')) |
| `deleted_at` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id)
CREATE UNIQUE INDEX vehicles_i1 ON vehicles (company_id,registration) WHERE deleted_at IS NULL;
CREATE INDEX vehicles_i2 ON vehicles (company_id,category_id,status,capacity_kg);
```

## 11 drivers

One linked staff account per driver in a company. Only active driver members may be dispatched. Soft delete with deleted_at.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `user_id` | `uuid` | no | — |
| `license_number` | `text` | no | — |
| `status` | `text` | no | CHECK (status IN ('available', 'off_duty', 'suspended', 'retired')) |
| `deleted_at` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
FOREIGN KEY (company_id,user_id) REFERENCES company_members(company_id,user_id),
UNIQUE (company_id,user_id)
CREATE UNIQUE INDEX drivers_i1 ON drivers (company_id,license_number) WHERE deleted_at IS NULL;
CREATE INDEX drivers_i2 ON drivers (company_id,status);
```

## 12 vehicle_documents

Private document metadata. Serve only through an authorized vehicle endpoint. Soft delete with deleted_at.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `vehicle_id` | `uuid` | no | — |
| `kind` | `text` | no | — |
| `object_key` | `text` | no | UNIQUE |
| `media_type` | `text` | no | — |
| `size_bytes` | `bigint` | no | CHECK (size_bytes > 0) |
| `expires_on` | `date` | yes | — |
| `status` | `text` | no | CHECK (status IN ('pending', 'ready', 'rejected', 'retired')) |
| `deleted_at` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
FOREIGN KEY (company_id,vehicle_id) REFERENCES vehicles(company_id,id)
CREATE INDEX vehicle_documents_i1 ON vehicle_documents (company_id,vehicle_id,status);
```

## 13 driver_documents

Restricted driver document metadata. No public file URLs. Soft delete with deleted_at.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `driver_id` | `uuid` | no | — |
| `kind` | `text` | no | — |
| `object_key` | `text` | no | UNIQUE |
| `media_type` | `text` | no | — |
| `size_bytes` | `bigint` | no | CHECK (size_bytes > 0) |
| `expires_on` | `date` | yes | — |
| `status` | `text` | no | CHECK (status IN ('pending', 'ready', 'rejected', 'retired')) |
| `deleted_at` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
FOREIGN KEY (company_id,driver_id) REFERENCES drivers(company_id,id)
CREATE INDEX driver_documents_i1 ON driver_documents (company_id,driver_id,status);
```

## 14 resource_blocks

Maintenance or leave interval for exactly one resource. Lock that resource against concurrent planning. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `vehicle_id` | `uuid` | yes | — |
| `driver_id` | `uuid` | yes | — |
| `window_` | `slot` | no | — |
| `reason` | `text` | no | — |
| `status` | `text` | no | CHECK (status IN ('active', 'cancelled')) |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
FOREIGN KEY (company_id,vehicle_id) REFERENCES vehicles(company_id,id),
FOREIGN KEY (company_id,driver_id) REFERENCES drivers(company_id,id),
CHECK (num_nonnulls(vehicle_id,driver_id)=1)
CREATE INDEX resource_blocks_i1 ON resource_blocks (company_id,vehicle_id,status);
CREATE INDEX resource_blocks_i2 ON resource_blocks (company_id,driver_id,status);
```

## 15 loads

Customer shipment. A draft may omit fields. Preserve the original booked load even after cancellation. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `customer_id` | `uuid` | no | REFERENCES users(id) |
| `pickup_id` | `uuid` | yes | REFERENCES locations(id) |
| `destination_id` | `uuid` | yes | REFERENCES locations(id) |
| `pickup_date` | `date` | yes | — |
| `goods_type` | `text` | yes | CHECK (btrim(goods_type) <> '') |
| `weight_kg` | `numeric(12,3)` | yes | CHECK (weight_kg > 0 AND weight_kg < 'Infinity') |
| `category_id` | `uuid` | yes | REFERENCES vehicle_categories(id) |
| `notes` | `text` | yes | — |
| `budget_pkr` | `money_pkr` | yes | CHECK (budget_pkr > 0) |
| `status` | `text` | no | CHECK (status IN ('draft', 'open', 'expired', 'cancelled', 'booked')) |

**Table constraints and additional indexes**

```sql
CHECK (pickup_id <> destination_id),
CHECK (status IN ('draft','cancelled') OR num_nulls(pickup_id,destination_id,pickup_date,goods_type,weight_kg,category_id)=0),
UNIQUE (id,customer_id)
CREATE INDEX loads_i1 ON loads (customer_id,status,created_at);
CREATE INDEX loads_i2 ON loads (pickup_id,destination_id,category_id,pickup_date) WHERE status='open';
CREATE INDEX loads_i3 ON loads (pickup_date) WHERE status='open';
```

## 16 load_images

Five slots include pending uploads. Remove failed or discarded links before reusing a slot. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `load_id` | `uuid` | no | REFERENCES loads(id) |
| `position` | `smallint` | no | CHECK (position BETWEEN 1 AND 5) |
| `object_key` | `text` | no | UNIQUE |
| `mime_type` | `text` | no | CHECK (mime_type IN ('image/jpeg','image/png')) |
| `size_bytes` | `integer` | no | CHECK (size_bytes BETWEEN 1 AND 5000000) |
| `status` | `text` | no | CHECK (status IN ('pending', 'ready', 'failed')) |

**Table constraints and additional indexes**

```sql
UNIQUE (load_id,position)

```

## 17 offers

Each revision inserts a new row and supersedes the previous submitted version. ID is also the confirmation token for that revision. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `load_id` | `uuid` | no | REFERENCES loads(id) |
| `carrier_id` | `uuid` | no | REFERENCES carriers(id) |
| `submitted_by` | `uuid` | no | REFERENCES users(id) |
| `revision` | `integer` | no | CHECK (revision > 0) |
| `price_pkr` | `money_pkr` | no | CHECK (price_pkr > 0) |
| `message` | `text` | yes | — |
| `status` | `text` | no | CHECK (status IN ('submitted', 'superseded', 'withdrawn', 'accepted', 'declined', 'expired', 'cancelled')) |

**Table constraints and additional indexes**

```sql
UNIQUE (load_id,carrier_id,revision),
UNIQUE (load_id,id,carrier_id,price_pkr)
CREATE UNIQUE INDEX offers_i1 ON offers (load_id,carrier_id) WHERE status='submitted';
CREATE UNIQUE INDEX offers_i2 ON offers (load_id) WHERE status='accepted';
CREATE INDEX offers_i3 ON offers (carrier_id,status,created_at);
```

## 18 bookings

One accepted price and carrier per shipment. Immutable snapshot contains the agreed shipment terms and category label. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `load_id` | `uuid` | no | UNIQUE |
| `customer_id` | `uuid` | no | REFERENCES users(id) |
| `offer_id` | `uuid` | no | UNIQUE |
| `carrier_id` | `uuid` | no | REFERENCES carriers(id) |
| `agreed_pkr` | `money_pkr` | no | CHECK (agreed_pkr > 0) |
| `terms` | `jsonb` | no | CHECK (jsonb_typeof(terms)='object') |
| `status` | `text` | no | CHECK (status IN ('confirmed', 'scheduled', 'in_transit', 'delivered', 'cancelled')) |

**Table constraints and additional indexes**

```sql
FOREIGN KEY (load_id,customer_id) REFERENCES loads(id,customer_id),
FOREIGN KEY (load_id,offer_id,carrier_id,agreed_pkr) REFERENCES offers(load_id,id,carrier_id,price_pkr),
UNIQUE (id,carrier_id)
CREATE INDEX bookings_i1 ON bookings (customer_id,status);
CREATE INDEX bookings_i2 ON bookings (carrier_id,status);
```

## 19 booking_events

Immutable progress and arrangement history. Latest event per track gives current state. No arrangement event means unarranged. A pending cancellation blocks pickup. Only sanitized details go to the customer. Append only. UPDATE and DELETE blocked by trigger.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `booking_id` | `uuid` | no | REFERENCES bookings(id) |
| `seq` | `integer` | no | CHECK (seq > 0) |
| `actor_id` | `uuid` | no | REFERENCES users(id) |
| `party` | `text` | no | CHECK (party IN ('customer', 'carrier', 'system')) |
| `track` | `text` | no | CHECK (track IN ('arrangement', 'cancellation', 'progress')) |
| `event` | `text` | no | CHECK (event IN ('proposed', 'agreed', 'rejected', 'requested', 'approved', 'scheduled', 'picked_up', 'in_transit', 'delayed', 'delivered')) |
| `summary` | `text` | yes | — |

**Table constraints and additional indexes**

```sql
CHECK ((track='arrangement' AND event IN ('proposed','agreed','rejected')) OR (track='cancellation' AND event IN ('requested','approved','rejected')) OR (track='progress' AND event IN ('scheduled','picked_up','in_transit','delayed','delivered'))),
UNIQUE (booking_id,seq)
CREATE INDEX booking_events_i1 ON booking_events (booking_id,track,seq);
```

## 20 personal_services

Individual service window and vehicle for a winning personal carrier. Booking status and events hold customer progress. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `booking_id` | `uuid` | no | UNIQUE |
| `carrier_id` | `uuid` | no | — |
| `user_id` | `uuid` | no | REFERENCES users(id) |
| `vehicle_id` | `uuid` | no | — |
| `window_` | `slot` | no | — |
| `status` | `text` | no | CHECK (status IN ('scheduled', 'in_transit', 'delivered', 'cancelled')) |

**Table constraints and additional indexes**

```sql
FOREIGN KEY (booking_id,carrier_id) REFERENCES bookings(id,carrier_id),
FOREIGN KEY (user_id,carrier_id) REFERENCES carriers(user_id,id),
FOREIGN KEY (user_id,vehicle_id) REFERENCES personal_vehicles(user_id,id),
EXCLUDE USING gist (vehicle_id WITH =,window_ WITH &&) WHERE (status IN ('scheduled','in_transit'))
CREATE INDEX personal_services_i1 ON personal_services (user_id,status);
```

## 21 reviews

Optional post-delivery feature. One review per booking side. Target is the other party on the booking. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `booking_id` | `uuid` | no | REFERENCES bookings(id) |
| `author_id` | `uuid` | no | REFERENCES users(id) |
| `side` | `text` | no | CHECK (side IN ('customer', 'carrier')) |
| `stars` | `smallint` | no | CHECK (stars BETWEEN 1 AND 5) |
| `comment` | `text` | yes | — |
| `status` | `text` | no | CHECK (status IN ('pending', 'published', 'hidden')) |

**Table constraints and additional indexes**

```sql
UNIQUE (booking_id,side)
CREATE INDEX reviews_i1 ON reviews (author_id,created_at);
```

## 22 internal_jobs

Private job without a marketplace listing or customer booking. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `pickup_id` | `uuid` | no | REFERENCES locations(id) |
| `destination_id` | `uuid` | no | REFERENCES locations(id) |
| `category_id` | `uuid` | no | REFERENCES vehicle_categories(id) |
| `weight_kg` | `numeric(12,3)` | no | CHECK (weight_kg > 0 AND weight_kg < 'Infinity') |
| `goods_type` | `text` | no | — |
| `pickup_date` | `date` | no | — |
| `revenue_pkr` | `money_pkr` | yes | — |
| `status` | `text` | no | CHECK (status IN ('open', 'planned', 'completed', 'cancelled')) |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
CHECK (pickup_id <> destination_id)
CREATE INDEX internal_jobs_i1 ON internal_jobs (company_id,status,pickup_date);
```

## 23 trips

A winning company booking or one internal job. Derive revenue from the source. Lock the job and booking before transitioning. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `booking_id` | `uuid` | yes | UNIQUE |
| `carrier_id` | `uuid` | yes | — |
| `internal_job_id` | `uuid` | yes | — |
| `window_` | `slot` | no | — |
| `status` | `text` | no | CHECK (status IN ('planned', 'assigned', 'acknowledged', 'picked_up', 'in_transit', 'delivered', 'closed', 'cancelled')) |
| `actual_km` | `numeric(12,3)` | yes | CHECK (actual_km >= 0 AND actual_km < 'Infinity') |
| `certified_by` | `uuid` | yes | — |
| `certified_at` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
FOREIGN KEY (company_id,internal_job_id) REFERENCES internal_jobs(company_id,id),
CHECK ((booking_id IS NOT NULL)=(carrier_id IS NOT NULL) AND num_nonnulls(booking_id,internal_job_id)=1),
FOREIGN KEY (company_id,carrier_id) REFERENCES carriers(company_id,id),
FOREIGN KEY (booking_id,carrier_id) REFERENCES bookings(id,carrier_id),
FOREIGN KEY (company_id,certified_by) REFERENCES company_members(company_id,user_id),
CHECK ((certified_by IS NULL)=(certified_at IS NULL) AND (status <> 'closed' OR certified_at IS NOT NULL)),
UNIQUE (company_id,internal_job_id)
CREATE INDEX trips_i1 ON trips (company_id,status,created_at);
```

## 24 assignments

Historical pair reservations. A reassignment releases the old row before inserting a replacement in one transaction. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `trip_id` | `uuid` | no | — |
| `vehicle_id` | `uuid` | no | — |
| `driver_id` | `uuid` | no | — |
| `assigned_by` | `uuid` | no | — |
| `window_` | `slot` | no | — |
| `status` | `text` | no | CHECK (status IN ('reserved', 'acknowledged', 'working', 'released', 'completed', 'cancelled')) |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
FOREIGN KEY (company_id,trip_id) REFERENCES trips(company_id,id),
FOREIGN KEY (company_id,vehicle_id) REFERENCES vehicles(company_id,id),
FOREIGN KEY (company_id,driver_id) REFERENCES drivers(company_id,id),
FOREIGN KEY (company_id,assigned_by) REFERENCES company_members(company_id,user_id),
EXCLUDE USING gist (company_id WITH =,vehicle_id WITH =,window_ WITH &&) WHERE (status IN ('reserved','acknowledged','working')),
EXCLUDE USING gist (company_id WITH =,driver_id WITH =,window_ WITH &&) WHERE (status IN ('reserved','acknowledged','working'))
CREATE UNIQUE INDEX assignments_i1 ON assignments (company_id,trip_id) WHERE status IN ('reserved','acknowledged','working');
CREATE INDEX assignments_i2 ON assignments (company_id,driver_id,status);
CREATE INDEX assignments_i3 ON assignments (company_id,trip_id);
```

## 25 trip_events

Append-only operational history, including exceptions and reopening reasons. Customer summaries are separate. Append only. UPDATE and DELETE blocked by trigger.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `trip_id` | `uuid` | no | — |
| `actor_id` | `uuid` | no | — |
| `event` | `text` | no | CHECK (event IN ('planned', 'assigned', 'acknowledged', 'picked_up', 'in_transit', 'delay', 'delivered', 'closed', 'reopened', 'cancelled')) |
| `occurred_at` | `timestamptz` | no | — |
| `notes` | `text` | yes | — |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
FOREIGN KEY (company_id,trip_id) REFERENCES trips(company_id,id),
FOREIGN KEY (company_id,actor_id) REFERENCES company_members(company_id,user_id)
CREATE INDEX trip_events_i1 ON trip_events (company_id,trip_id,occurred_at);
```

## 26 expenses

One cost per current revision. Correction creates a successor and marks its predecessor superseded in the same transaction. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `trip_id` | `uuid` | no | — |
| `submitted_by` | `uuid` | no | — |
| `kind` | `text` | no | CHECK (kind IN ('fuel', 'driver', 'tolls', 'maintenance', 'handling', 'empty_return', 'other')) |
| `amount_pkr` | `money_pkr` | no | CHECK (amount_pkr > 0) |
| `incurred_on` | `date` | no | — |
| `status` | `text` | no | CHECK (status IN ('pending', 'approved', 'rejected', 'superseded')) |
| `decided_by` | `uuid` | yes | — |
| `decision_reason` | `text` | yes | — |
| `replaces_id` | `uuid` | yes | — |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
FOREIGN KEY (company_id,trip_id) REFERENCES trips(company_id,id),
FOREIGN KEY (company_id,submitted_by) REFERENCES company_members(company_id,user_id),
FOREIGN KEY (company_id,decided_by) REFERENCES company_members(company_id,user_id),
CHECK (status NOT IN ('approved','rejected') OR (decided_by IS NOT NULL AND decision_reason IS NOT NULL)),
UNIQUE (company_id,trip_id,id),
FOREIGN KEY (company_id,trip_id,replaces_id) REFERENCES expenses(company_id,trip_id,id),
CHECK (replaces_id <> id),
UNIQUE (company_id,replaces_id)
CREATE INDEX expenses_i1 ON expenses (company_id,trip_id,status);
CREATE INDEX expenses_i2 ON expenses (company_id,incurred_on);
```

## 27 planning_runs

One time-bounded company planning request. Preserve solver assumptions, data revision and feasibility separately from assignment. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `requested_by` | `uuid` | no | — |
| `window_` | `slot` | no | — |
| `input_version` | `text` | no | — |
| `settings` | `jsonb` | no | CHECK (jsonb_typeof(settings)='object') |
| `status` | `text` | no | CHECK (status IN ('queued', 'running', 'ranked', 'optimal', 'feasible', 'infeasible', 'timed_out', 'failed')) |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
FOREIGN KEY (company_id,requested_by) REFERENCES company_members(company_id,user_id)
CREATE INDEX planning_runs_i1 ON planning_runs (company_id,status,created_at);
```

## 28 ai_recommendations

Candidate or unassigned result for a planned trip. Inputs record route source, time, distances, cost breakdown and explanation. Never a reservation. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | no | REFERENCES companies(id) |
| `run_id` | `uuid` | no | — |
| `trip_id` | `uuid` | no | — |
| `vehicle_id` | `uuid` | yes | — |
| `driver_id` | `uuid` | yes | — |
| `score` | `numeric(6,3)` | yes | CHECK (score BETWEEN 0 AND 100) |
| `estimated_revenue_pkr` | `money_pkr` | yes | — |
| `estimated_cost_pkr` | `money_pkr` | yes | — |
| `evidence` | `jsonb` | no | CHECK (jsonb_typeof(evidence)='object') |
| `status` | `text` | no | CHECK (status IN ('candidate', 'recommended', 'excluded', 'unassigned')) |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id),
FOREIGN KEY (company_id,run_id) REFERENCES planning_runs(company_id,id),
FOREIGN KEY (company_id,trip_id) REFERENCES trips(company_id,id),
FOREIGN KEY (company_id,vehicle_id) REFERENCES vehicles(company_id,id),
FOREIGN KEY (company_id,driver_id) REFERENCES drivers(company_id,id),
CHECK (status NOT IN ('candidate','recommended') OR num_nulls(vehicle_id,driver_id,score)=0)
CREATE UNIQUE INDEX ai_recommendations_i1 ON ai_recommendations (company_id,run_id,trip_id) WHERE status='recommended';
CREATE INDEX ai_recommendations_i2 ON ai_recommendations (company_id,run_id,trip_id,score);
```

## 29 outbox_events

Transactional queue. Reference IDs are event-specific routing metadata. Personal or marketplace events have no tenant. No private message bodies. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | yes | REFERENCES companies(id) |
| `event_type` | `text` | no | — |
| `resource_id` | `uuid` | no | — |
| `status` | `text` | no | CHECK (status IN ('pending', 'leased', 'delivered', 'failed')) |
| `attempts` | `integer` | no | DEFAULT 0 CHECK (attempts >= 0) |
| `next_attempt_at` | `timestamptz` | no | DEFAULT now() |
| `lease_until` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

```sql
UNIQUE (company_id,id)
CREATE INDEX outbox_events_i1 ON outbox_events (status,next_attempt_at);
```

## 30 notifications

One authorized recipient per event. A company notice requires membership. Mark read by timestamp. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | yes | REFERENCES companies(id) |
| `user_id` | `uuid` | no | REFERENCES users(id) |
| `event_id` | `uuid` | no | REFERENCES outbox_events(id) |
| `message` | `text` | no | — |
| `read_at` | `timestamptz` | yes | — |

**Table constraints and additional indexes**

```sql
FOREIGN KEY (company_id,user_id) REFERENCES company_members(company_id,user_id),
FOREIGN KEY (company_id,event_id) REFERENCES outbox_events(company_id,id),
UNIQUE (event_id,user_id)
CREATE INDEX notifications_i1 ON notifications (user_id,company_id,created_at);
```

## 31 audit_logs

Append-only redacted action facts. Target IDs can outlive records. Null actor denotes a system action. Append only. UPDATE and DELETE blocked by trigger.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | yes | REFERENCES companies(id) |
| `actor_id` | `uuid` | yes | REFERENCES users(id) |
| `request_id` | `uuid` | no | — |
| `action` | `text` | no | — |
| `target_type` | `text` | no | — |
| `target_id` | `uuid` | no | — |
| `result` | `text` | no | CHECK (result IN ('success', 'denied', 'failed')) |
| `reason` | `text` | yes | — |

**Table constraints and additional indexes**

```sql

CREATE INDEX audit_logs_i1 ON audit_logs (company_id,created_at);
CREATE INDEX audit_logs_i2 ON audit_logs (request_id);
```

## 32 idempotency_keys

One command receipt per actor, operation, workspace and key. A null company means a personal operation. Expiry supports retention cleanup. Retain history unless a documented cleanup applies.

| Column | PostgreSQL type | NULL | Rules and allowed values |
|---|---|---|---|
| `id` | `uuid` | no | PRIMARY KEY DEFAULT gen_random_uuid() |
| `created_at` | `timestamptz` | no | DEFAULT now() |
| `updated_at` | `timestamptz` | no | DEFAULT now() |
| `company_id` | `uuid` | yes | REFERENCES companies(id) |
| `actor_id` | `uuid` | no | REFERENCES users(id) |
| `operation` | `text` | no | — |
| `retry_key` | `uuid` | no | — |
| `request_digest` | `text` | no | — |
| `result_id` | `uuid` | yes | — |
| `expires_at` | `timestamptz` | no | — |

**Table constraints and additional indexes**

```sql
UNIQUE NULLS NOT DISTINCT (actor_id,company_id,operation,retry_key)
CREATE INDEX idempotency_keys_i1 ON idempotency_keys (expires_at);
```

