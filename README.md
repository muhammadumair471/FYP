# Dispatch AI

**Intelligent Freight Load Matching and Profit Optimization**

BS Computer Science final year project for freight transportation in Pakistan.

Dispatch AI connects customers and carriers through a freight marketplace. A customer posts a shipment, compares offers and accepts one to create a booking. The private fleet workspace lets each company assign its own trucks and drivers, track trips and expenses, and evaluate profitability.

Start with the [software engineering handbook](docs/ENGINEERING.md) for workflows, responsibilities, decision rules and verification. Run `.\.venv\Scripts\python.exe -m scripts.traceability` from backend to check the requirements and generate a searchable API and database reference.

## Container setup

[Docker Compose, migrations and production checklist](docs/DEPLOYMENT.md) · [Expo builds](mobile-app/BUILD.md)

## Current status

[Road estimates](backend/ROUTING.md) use an optional OSRM server for authenticated coordinate and city requests. Smart matching can opt in separately.

The [customer web portal](frontend-web/CUSTOMER.md), [transporter portal](frontend-web/TRANSPORTER.md) and [fleet workspace](frontend-web/FLEET.md) use FastAPI. Demo activity uses separate browser-local sample data. Use fictional cargo only in the demo. Legacy email-only profiles cannot log in.

FastAPI serves /health, /api/v1/health, /api/v1/health/db and /docs. [PostgreSQL and Alembic](backend/POSTGRESQL.md) manage [34 mapped tables and company access policies](backend/MODELS.md). [Authentication and role checks](backend/AUTH.md) and [company onboarding](backend/ONBOARDING.md) are available. [Fleet records and private uploads](backend/FLEET.md) are available. [Customer shipments and eligible load search](backend/LOADS.md) are available. [Transporter offers and comparison](backend/OFFERS.md) are available. [Offer acceptance and booking history](backend/BOOKINGS.md) are available through FastAPI. [Company dispatch and driver updates](backend/TRIPS.md) are available through FastAPI. [Trip expenses and owner profit reports](backend/EXPENSES.md) are available through FastAPI. The [Expo mobile client](mobile-app/README.md) supports customer and carrier marketplace workflows. [Heuristic matching](ai-engine/README.md) ranks eligible truck and driver pairs. [Multi-trip optimization](ai-engine/optimization/README.md) compares submitted plans. The SQL design and OpenAPI contract are review and testing artifacts. They are not connected to the demo.

## Repository layout

| Folder | Contents |
|---|---|
| [frontend-web](frontend-web/) | React, Vite, Tailwind CSS, React Router, Lucide, Manrope and Playwright |
| [backend](backend/) | FastAPI, SQLAlchemy 2.x, PostgreSQL and Alembic |
| [ai-engine](ai-engine/) | [Smart Load Matching](ai-engine/README.md) for planned company trips |
| [mobile-app](mobile-app/) | Expo mobile marketplace for customers and transporters |
| [docs](docs/) | Requirements, architecture, database and API contracts |

All five folders belong to one Git repository. Run Git commands from the root. Do not initialize separate repositories inside these folders.

## Run the web demo on Windows

Use Node.js 22.20.0 and npm 10.9.3 or compatible versions. Run these PowerShell commands from the repository root for a fresh checkout. If dependencies are already installed, skip `npm.cmd ci` to preserve the current installation.

```powershell
Set-Location .\frontend-web
node --version
npm.cmd --version
npm.cmd ci
npm.cmd run dev
```

Open the local address printed by Vite, normally http://localhost:5173. Stay on the same origin and browser profile throughout the walkthrough. Start PostgreSQL and FastAPI using the [web setup guide](frontend-web/README.md) before signing in.

### Walkthrough

1. For the browser-only demo, register as a customer and open **Demo activity** from Workspace. Choose **+ Demo load**. The homepage **Post a load** action publishes through the real API.
2. Log out using the profile menu. Register a transporter with a different fictional email.
3. Search for the route, submit a quote and check **Demo activity**.
4. Log back in as the customer. Open **Demo activity**, accept the offer and refresh to verify the booking. Use a shipment you posted so you can act as its owner.

### Build and test

Open a second PowerShell window at the repository root. Microsoft Edge is required for the browser test. Playwright starts or reuses the development server on port 5173.

```powershell
Set-Location .\frontend-web
npm.cmd run build
if ($LASTEXITCODE -ne 0) { throw 'Web build failed' }
npm.cmd test
if ($LASTEXITCODE -ne 0) { throw 'Browser test failed' }
```

The browser tests use mocked authentication to cover session rotation, role navigation, route search, customer posting, a transporter quote, acceptance and persistence after refresh. It cannot validate server permissions or concurrent bookings.

## Design decisions

- One versioned API and PostgreSQL database will serve both clients. Each company’s private records must remain isolated.
- Vehicle eligibility uses the registered capacity in kilograms for each vehicle. A category label alone cannot establish capacity.
- In version 1, payment happens directly between the parties. The platform records the arrangement status only.
- Recommendations require human confirmation. Synthetic examples do not establish market rates or model accuracy.

## Project references

- [Software requirements](docs/SRS.md) and [Word copy](docs/Dispatch_AI_SRS.docx)
- [Initial architecture review](docs/SYSTEM_ARCHITECTURE.md) and [modular monolith design](docs/MODULAR_MONOLITH.md)
- [PostgreSQL design and verification](docs/database/README.md) and [entity relationship diagram](docs/database/ERD.svg)
- [REST contract and validation](docs/api/v1/README.md) and [OpenAPI 3.1](docs/api/v1/openapi.json)
- [Windows Git setup, first commit and GitHub publication](docs/GIT_SETUP.md)

### Code guide

The web client uses JavaScript and JSX throughout. See the [frontend setup and file map](frontend-web/README.md). The [navigation tests](frontend-web/shell.spec.js) cover keyboard operation and routing. The [marketplace test](frontend-web/market.spec.js) exercises the existing local booking journey.

## Working safely

Keep credentials in server environment variables or a local secret store. Never commit tokens, private keys, actual uploads, personal records or database exports. Vite client variables are visible in the browser. Review staged files before every commit. Track source, documentation, migrations and package lockfiles.
