# UML and architecture diagrams
Sources are in [`src/`](src) (Mermaid). GitHub renders the code blocks below; SVG exports sit next to this file. Regenerate with `python scripts/build_diagrams.py`.

## Use cases

```mermaid
flowchart LR
  admin(["Network director<br/>ADMIN"])
  manager(["Agency manager<br/>MANAGER"])
  dispatcher(["Dispatcher<br/>DISPATCHER"])
  seller(["Seller (external)"])

  subgraph SL["SmartLogistics"]
    uc1["Sign in"]
    uc2["Register / import parcels"]
    uc3["Check parcels in at the agency"]
    uc4["Plan a delivery run"]
    uc5["Start a run"]
    uc6["Close a run: pointage + cash"]
    uc7["Decide a return / hand back to seller"]
    uc8["Handle claims (48 h target)"]
    uc9["Record expenses"]
    uc10["Dashboard and performance tables"]
    uc11["Return attribution per courier"]
    uc12["Profitability per seller / agency"]
    uc13["Export Excel / PDF"]
    uc14["Anonymise a recipient"]
  end

  dispatcher --- uc1 & uc2 & uc3 & uc4 & uc5 & uc6 & uc7 & uc8 & uc10
  manager --- uc1 & uc9 & uc10 & uc11 & uc12 & uc13
  admin --- uc1 & uc10 & uc11 & uc12 & uc13 & uc14
  seller -. "sends a CSV file" .-> uc2
  manager -. "inherits dispatcher use cases" .-> dispatcher
```

SVG: [01-use-cases.svg](01-use-cases.svg)

## Domain class diagram

```mermaid
classDiagram
  direction LR
  class Agency {
    +int id
    +string code
    +string name
    +string city
  }
  class Sector {
    +int id
    +string name
  }
  class Courier {
    +int id
    +string displayName
    +Vehicle vehicle
    +bool active
    +capacity() int
  }
  class Seller {
    +int id
    +string name
    +Money deliveryFee
    +Money returnFee
  }
  class Parcel {
    +string trackingCode
    +ParcelStatus status
    +int attempts
    +Money codAmount
    +Money deliveryFee
    +Money returnFee
    +ReturnReason returnReason
    +transitionTo(target, reason)
  }
  class DeliveryRun {
    +date runDate
    +RunStatus status
    +Money expectedCash
    +Money declaredCash
    +cashGap() Money
    +start()
    +close(outcomes, declaredCash)
  }
  class RunStop {
    +int attemptNo
    +StopOutcome outcome
    +FailureReason failureReason
  }
  class StatusChange {
    +ParcelStatus from
    +ParcelStatus to
    +string reason
    +datetime changedAt
  }
  class Claim {
    +ClaimType type
    +ClaimStatus status
    +datetime responseDueAt
    +isOverdue(now) bool
  }
  class Expense {
    +ExpenseCategory category
    +Money amount
    +date spentOn
  }
  class User {
    +string email
    +Role role
  }
  Agency "1" *-- "many" Sector
  Agency "1" o-- "many" Courier
  Courier "many" -- "many" Sector : covers (priority)
  Seller "1" --> "many" Parcel : ships
  Sector "1" --> "many" Parcel : destination
  Parcel "1" *-- "many" StatusChange : history
  DeliveryRun "1" *-- "many" RunStop
  RunStop "many" --> "1" Parcel
  Courier "1" --> "many" DeliveryRun
  Parcel "1" --> "many" Claim
  Agency "1" --> "many" Expense
  User "many" --> "0..1" Agency : scoped to
```

SVG: [02-domain-classes.svg](02-domain-classes.svg)

## Parcel lifecycle (state machine)

```mermaid
stateDiagram-v2
  direction LR
  [*] --> CREATED : registered / imported
  CREATED --> RECEIVED : check-in at agency (manual)
  CREATED --> CANCELLED : cancelled before pickup (manual)
  RECEIVED --> ASSIGNED : added to a run
  RECEIVED --> RETURNING : seller cancels, damaged (manual)
  ASSIGNED --> RECEIVED : removed from a planned run
  ASSIGNED --> FAILED_ATTEMPT : removed from a planned run (attempts > 0)
  ASSIGNED --> OUT_FOR_DELIVERY : run started (attempts + 1)
  OUT_FOR_DELIVERY --> DELIVERED : pointage = delivered
  OUT_FOR_DELIVERY --> FAILED_ATTEMPT : pointage = failed
  OUT_FOR_DELIVERY --> RETURNING : pointage = refused
  FAILED_ATTEMPT --> ASSIGNED : re-planned (attempts < 3)
  FAILED_ATTEMPT --> RETURNING : 3rd failure (automatic) or manual decision
  RETURNING --> RETURNED : handed back to seller (manual)
  DELIVERED --> [*]
  RETURNED --> [*]
  CANCELLED --> [*]
```

SVG: [03-parcel-lifecycle.svg](03-parcel-lifecycle.svg)

## Sequence — closing a run (pointage + cash reconciliation)

```mermaid
sequenceDiagram
  autonumber
  actor D as Dispatcher
  participant UI as React app
  participant API as Flask API (/runs/{id}/close)
  participant S as RunService
  participant DB as SQLite
  D->>UI: Check every parcel + enter cash handed in
  UI->>API: POST {declared_cash_cents, stops[]} + X-CSRF-Token
  API->>API: Authenticate cookie, verify CSRF, validate body (Pydantic)
  API->>S: close_run(user, run_id, data)
  S->>DB: BEGIN IMMEDIATE
  S->>DB: Load run (must be IN_PROGRESS, in user's agency)
  alt a parcel of the run is missing from stops
    S-->>API: 422 MISSING_POINTAGE (tracking codes)
  else all parcels checked
    loop each stop
      S->>S: check_transition(OUT_FOR_DELIVERY → target)
      S->>DB: UPDATE parcel status and timestamps, INSERT history, UPDATE run_stop
      opt 3rd failed attempt
        S->>DB: UPDATE parcel → RETURNING (UNREACHABLE) + history
      end
    end
    S->>S: expected = Σ COD of delivered, gap = declared − expected
    S->>DB: UPDATE run → CLOSED (cash fields), INSERT audit_log
    S->>DB: COMMIT
    S-->>API: run + summary
    API-->>UI: 200 JSON
    UI-->>D: Summary, alert banner if gap ≠ 0
  end
```

SVG: [04-sequence-close-run.svg](04-sequence-close-run.svg)

## Sequence — sign-in and CSRF protection

```mermaid
sequenceDiagram
  autonumber
  actor U as User
  participant UI as React app
  participant API as Flask API
  participant L as Login throttle
  participant DB as SQLite
  U->>UI: e-mail + password
  UI->>API: POST /api/v1/auth/login (JSON)
  API->>L: blocked(email, IP)?
  alt 5 failures in 15 min
    API-->>UI: 429 TOO_MANY_ATTEMPTS
  else allowed
    API->>DB: SELECT user by e-mail
    API->>API: scrypt verify (constant time, dummy hash if unknown e-mail)
    alt invalid
      API->>L: register failure
      API-->>UI: 401 INVALID_CREDENTIALS
    else valid
      API->>DB: UPDATE last_login_at, INSERT audit_log
      API-->>UI: 200 user + Set-Cookie sl_session (JWT, HttpOnly, SameSite=Strict) + sl_csrf
      Note over UI,API: Every later write sends header X-CSRF-Token = cookie sl_csrf
    end
  end
```

SVG: [05-sequence-login.svg](05-sequence-login.svg)

## Activity — a day in an agency

```mermaid
flowchart TD
  A([Morning]) --> B["Check in parcels picked up from sellers<br/>(paste or scan tracking codes)"]
  B --> C{"Parcels ready?<br/>RECEIVED or FAILED_ATTEMPT < 3"}
  C -- yes --> D["Planning: parcels grouped by district,<br/>suggested courier, capacity bar"]
  C -- no --> Z([Nothing to plan])
  D --> E["Create runs (one per courier and day)"]
  E --> F["Start runs: parcels out for delivery"]
  F --> G([Courier delivers])
  G --> H["Evening: pointage of every parcel<br/>delivered / failed / refused"]
  H --> I["Enter cash handed in"]
  I --> J{"Gap = declared − expected"}
  J -- "≠ 0" --> K["Alert: cash gap to investigate"]
  J -- "= 0" --> L["Run closed"]
  K --> L
  H --> M{"3rd failure or refusal?"}
  M -- yes --> N["Return to seller (RETURNING)"]
  M -- no --> C
  L --> O["Dashboard and attribution updated"]
```

SVG: [06-activity-daily-operations.svg](06-activity-daily-operations.svg)

## Component diagram

```mermaid
flowchart TB
  subgraph Browser
    SPA["React 19 + TypeScript SPA<br/>pages · components · charts (SVG)"]
  end
  subgraph Server["Flask 3 application (Python 3.13)"]
    WEB["web.py<br/>static assets + SPA fallback + security headers"]
    API["api/ — controllers (blueprint /api/v1)<br/>Pydantic request schemas"]
    AUTH["auth.py · security.py<br/>JWT cookie, CSRF, RBAC, throttling"]
    SVC["services/ — use cases & transactions"]
    DOM["domain/ — pure business rules<br/>state machine · KPI · profitability · attribution"]
    REPO["repositories/ — SQL (parameterised)"]
    EXP["exports/ — Excel (openpyxl), PDF (reportlab)"]
  end
  DB[("SQLite<br/>STRICT tables, FKs, CHECKs, views")]
  SPA -- "fetch JSON, cookies" --> API
  SPA -- "GET /, /assets/*" --> WEB
  API --> AUTH
  API --> SVC
  SVC --> DOM
  SVC --> REPO
  SVC --> EXP
  REPO --> DB
```

SVG: [07-components.svg](07-components.svg)

## Deployment diagram

```mermaid
flowchart LR
  user["Browser"] -- "HTTPS (reverse proxy in production)" --> c
  subgraph host["Docker host"]
    subgraph c["container smartlogistics:latest"]
      g["gunicorn (2 workers)<br/>smartlogistics:create_app()"]
      st["frontend/dist (built in a Node stage)"]
    end
    v[("volume sl-data<br/>/data/smartlogistics.db")]
  end
  g --> st
  g --> v
  ci["GitHub Actions<br/>tests · build · image"] -. builds .-> c
```

SVG: [08-deployment.svg](08-deployment.svg)

## Entity-relationship diagram

```mermaid
erDiagram
  AGENCIES ||--o{ SECTORS : has
  AGENCIES ||--o{ COURIERS : employs
  AGENCIES ||--o{ USERS : "scopes (non-admin)"
  AGENCIES ||--o{ EXPENSES : records
  AGENCIES ||--o{ DELIVERY_RUNS : organises
  COURIERS ||--o{ COURIER_SECTORS : covers
  SECTORS ||--o{ COURIER_SECTORS : "covered by"
  SELLERS ||--o{ PARCELS : ships
  CATEGORIES ||--o{ PARCELS : classifies
  SECTORS ||--o{ PARCELS : "destination of"
  COURIERS |o--o{ PARCELS : "last handled"
  COURIERS ||--o{ DELIVERY_RUNS : drives
  DELIVERY_RUNS ||--o{ RUN_STOPS : contains
  PARCELS ||--o{ RUN_STOPS : "attempted in"
  PARCELS ||--o{ PARCEL_STATUS_HISTORY : logs
  PARCELS ||--o{ CLAIMS : "subject of"
  USERS |o--o{ AUDIT_LOG : performs

  AGENCIES { int id PK
    text code UK
    text name
    text city }
  SECTORS { int id PK
    int agency_id FK
    text name }
  COURIERS { int id PK
    int agency_id FK
    text display_name
    text vehicle }
  COURIER_SECTORS { int courier_id PK,FK
    int sector_id PK,FK
    int priority }
  SELLERS { int id PK
    text name UK
    int delivery_fee_cents
    int return_fee_cents }
  CATEGORIES { text code PK
    text label }
  PARCELS { int id PK
    text tracking_code UK
    int seller_id FK
    int agency_id FK
    int sector_id FK
    int courier_id FK
    text status
    int attempts
    int cod_amount_cents
    text return_reason
    text received_at }
  DELIVERY_RUNS { int id PK
    int courier_id FK
    text run_date
    text status
    int expected_cash_cents
    int declared_cash_cents
    int cash_gap_cents }
  RUN_STOPS { int run_id PK,FK
    int parcel_id PK,FK
    int attempt_no
    text outcome
    text failure_reason }
  PARCEL_STATUS_HISTORY { int id PK
    int parcel_id FK
    text from_status
    text to_status
    text changed_at }
  CLAIMS { int id PK
    int parcel_id FK
    text type
    text status
    text response_due_at }
  EXPENSES { int id PK
    int agency_id FK
    text category
    int amount_cents
    text spent_on }
  USERS { int id PK
    text email UK
    text role
    int agency_id FK }
  AUDIT_LOG { int id PK
    int user_id FK
    text action
    text entity }
```

SVG: [09-erd.svg](09-erd.svg)

## Analytics data flow

```mermaid
flowchart LR
  P[("parcels<br/>+ history")] --> V["v_parcel_outcomes<br/>cohort by intake date"]
  V --> K["SQL aggregates<br/>GROUP BY · HAVING · window functions"]
  E[("expenses")] --> PR["Pro-rating by month<br/>(domain/profitability.py)"]
  K --> KPI["KPI block + thresholds<br/>(domain/kpi.py, exact integer comparison)"]
  PR --> FIN["Revenue · cost · margin"]
  V --> F["Finalised parcels → pandas DataFrame"]
  F --> A["Attribution<br/>SRR · z-test · chi-square · Wilson CI<br/>(domain/attribution.py)"]
  KPI --> API["/api/v1/analytics/*"]
  FIN --> API
  A --> API
  API --> UI["Dashboard · tables · charts"]
  API --> X["Excel / PDF exports"]
```

SVG: [10-analytics-dataflow.svg](10-analytics-dataflow.svg)
