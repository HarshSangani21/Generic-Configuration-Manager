# Generic Configuration Manager (GCM) — System Documentation

Centralized, domain-agnostic, real-time configuration management system designed to support read-heavy client applications and visual control panels.

---

## 📖 Table of Contents
1. [System Architecture](#-system-architecture)
2. [Database Schema](#-database-schema)
3. [Caching & Event-Driven Invalidation](#-caching--event-driven-invalidation)
4. [Real-Time Configuration Updates (SSE)](#-real-time-configuration-updates-sse)
5. [API Endpoint Directory](#-api-endpoint-directory)
6. [Frontend Design & Components](#-frontend-design--components)
7. [Local Setup & Verification](#-local-setup--verification)
8. [Production GCP Deployment Architecture](#-production-gcp-deployment-architecture)

---

## 🏗️ System Architecture

The GCM separates operations into two distinct planes: a **Control Plane** (for admin mutations) and a **Data Plane** (for extreme read performance delivery).

```mermaid
graph TB
    subgraph "Control Plane (Writes — JWT Session)"
        AdminUI["🖥️ Management UI<br/>(React SPA)"]
        AdminAPI["⚙️ Admin API<br/>(FastAPI)"]
        PG[("🐘 PostgreSQL<br/>(Source of Truth)")]
    end

    subgraph "Data Plane (Reads — API Key)"
        ConfigAPI["🚀 Config Delivery API<br/>(FastAPI)"]
        Redis[("⚡ Redis Cache")]
        SSE["📡 SSE Stream<br/>(Real-time Push)"]
    end

    subgraph "Clients (Config Consumers)"
        App1["📱 Client App A<br/>(EventSource/SSE)"]
        App2["🌐 Client App B<br/>(REST API)"]
    end

    AdminUI -->|"CRUD Operations"| AdminAPI
    AdminAPI -->|"Read/Write"| PG
    AdminAPI -->|"Delete Cache"| Redis
    AdminAPI -->|"Publish Update"| SSE

    ConfigAPI -->|"Cache Hit?"| Redis
    Redis -.->|"Cache Miss"| PG
    ConfigAPI -->|"Serve Config"| App2
    SSE -->|"Push Live Config"| App1
```

### Key Highlights
*   **Logical Isolation**: Separates administration (JWT-secured writes) from high-speed configuration distribution (API-key-secured reads).
*   **Scale Scopes**: Designed for a $10,000:1$ read-to-write ratio. Caching and streaming layers offload direct traffic from the PostgreSQL database.

---

## 🗄️ Database Schema

Implemented on **PostgreSQL 16** with strict foreign keys, indexes, and cascades.

```mermaid
erDiagram
    organizations ||--o{ projects : "has many"
    organizations ||--o{ users : "has many"
    projects ||--o{ environments : "has many"
    projects ||--o{ api_keys : "has many"
    environments ||--o{ config_items : "has many"
    config_items ||--o{ config_history : "versioned by"
    users ||--o{ config_history : "changed by"

    organizations {
        uuid id PK
        varchar name
        varchar slug UK "slugified name"
        timestamp created_at
    }

    users {
        uuid id PK
        uuid org_id FK
        varchar email UK
        varchar password_hash
        varchar role "owner | admin | viewer"
        timestamp created_at
    }

    projects {
        uuid id PK
        uuid org_id FK
        varchar name
        varchar slug UK
        text description
        timestamp created_at
    }

    environments {
        uuid id PK
        uuid project_id FK
        varchar name "dev | staging | prod"
        varchar slug
        varchar color "for safety visualization"
        int sort_order
        timestamp created_at
    }

    config_items {
        uuid id PK
        uuid environment_id FK
        varchar key
        jsonb value "flexible typed JSONB values"
        varchar value_type "string | integer | boolean | json"
        text description
        boolean is_secret "masked in list views"
        int version "increments on updates"
        timestamp updated_at
        timestamp created_at
    }

    config_history {
        uuid id PK
        uuid config_item_id FK
        uuid changed_by FK
        jsonb old_value
        jsonb new_value
        int version
        varchar change_type "created | updated | deleted"
        timestamp changed_at
    }

    api_keys {
        uuid id PK
        uuid project_id FK
        uuid environment_id FK "nullable - scope to env or project"
        varchar key_hash UK "SHA-256 hash"
        varchar key_prefix "first 12 chars"
        varchar label
        varchar permission "read | read_write"
        boolean is_active
        timestamp expires_at
        timestamp created_at
    }
```

### JSONB Column Types
All config values are stored in a single JSONB column. The system enforces strict type validation at the API level according to `value_type`:
*   `string`: Standard text validation.
*   `integer`: Strict integer types (preventing booleans).
*   `boolean`: JSON boolean values (`true` / `false`).
*   `json`: Complex nested objects or lists.

---

## ⚡ Caching & Event-Driven Invalidation

To support high-throughput configurations reads, GCM uses a **Cache-Aside + Write-Through Invalidation** pattern via **Redis**.

```
[Read Path]
Client GET /config --> Check Redis Cache --> [Hit] Return cached configurations payload
                                        --> [Miss] Load DB --> Set Redis Cache --> Return payload

[Write Path]
Admin PUT /configs --> Update DB --> Commit Transaction --> Delete Redis Cache Key --> Publish Pub/Sub event
```

*   **Concurrency safety**: We explicitly commit the SQL transaction **before** calling Redis cache deletion. This prevents a race condition where a concurrent read could fetch and re-cache stale data before the SQL write finishes committing.
*   **Fail-silent resilience**: If the Redis server experiences down-time, cache operations fail gracefully with warnings and fall back directly to database reads, guaranteeing high availability.

---

## 📡 Real-Time Configuration Updates (SSE)

Instead of clients polling the servers continuously, GCM exposes a unidirectional streaming endpoint.

1.  **Subscription**: The client establishes a standard HTTP connection to:
    `GET /api/v1/config/{project}/{env}/stream?api_key=gcm_...`
2.  **Authentication**: The connection accepts the API Key via the query parameters, enabling native browser `EventSource` clients (which cannot specify custom headers) to connect securely.
3.  **Broker (Redis Pub/Sub)**:
    *   API instances subscribe to Redis channels named `config_events:{project_slug}:{env_slug}`.
    *   Upon any configuration write, GCM publishes a payload containing: `{ "key": "...", "value": "...", "version": 2 }` to the channel.
    *   The SSE endpoint streams this data instantly as standard `text/event-stream` chunks.

---

## 🔌 API Endpoint Directory

### 1. Control Plane APIs (Authentication Required - Bearer Token)

| Area | Method | Endpoint | Description |
| :--- | :--- | :--- | :--- |
| **Auth** | `POST` | `/api/v1/auth/register` | Sign up organization owner & onboard tenant workspace. |
| **Auth** | `POST` | `/api/v1/auth/login` | Authenticate user and return Access/Refresh JWT tokens. |
| **Auth** | `POST` | `/api/v1/auth/refresh` | Renew Access JWT token using Refresh token. |
| **Auth** | `GET` | `/api/v1/auth/me` | Fetch active profile metadata. |
| **Orgs** | `GET` | `/api/v1/orgs/current` | Get current organization details. |
| **Orgs** | `PUT` | `/api/v1/orgs/current` | Update organization name. (Owner only) |
| **Projects** | `GET` | `/api/v1/projects/` | List all projects in organization. |
| **Projects** | `POST` | `/api/v1/projects/` | Create a new project. (Admin only) |
| **Projects** | `PUT` | `/api/v1/projects/{slug}` | Edit project metadata. (Admin only) |
| **Projects** | `DELETE`| `/api/v1/projects/{slug}` | Delete project. (Owner only) |
| **Envs** | `GET` | `/api/v1/projects/{slug}/environments/` | List project environments. |
| **Envs** | `POST` | `/api/v1/projects/{slug}/environments/` | Create environment. (Admin only) |
| **Envs** | `DELETE`| `/api/v1/projects/{slug}/environments/{env_slug}`| Delete environment. (Owner only) |
| **Configs** | `GET` | `/api/v1/projects/{proj}/environments/{env}/configs/` | List config items (Secret fields are masked with `******`). |
| **Configs** | `POST` | `/api/v1/projects/{proj}/environments/{env}/configs/` | Create configuration item. (Admin only) |
| **Configs** | `PUT` | `/api/v1/projects/{proj}/environments/{env}/configs/{key}` | Edit config value & auto-increment version. (Admin only) |
| **Configs** | `DELETE`| `/api/v1/projects/{proj}/environments/{env}/configs/{key}` | Delete config item. (Admin only) |
| **Configs** | `GET` | `/api/v1/projects/{proj}/environments/{env}/configs/{key}/history` | Get version audit trail. |
| **Configs** | `POST` | `/api/v1/projects/{proj}/environments/{env}/configs/{key}/rollback/{version}`| Revert config to a specific version. (Admin only) |
| **Tokens** | `GET` | `/api/v1/projects/{slug}/api-keys/` | List generated client keys. |
| **Tokens** | `POST` | `/api/v1/projects/{slug}/api-keys/` | Generate API Key scoped to project or env. (Admin only) |
| **Tokens** | `DELETE`| `/api/v1/projects/{slug}/api-keys/{id}` | Revoke client key. (Admin only) |

### 2. Data Plane APIs (Client APIs - Authenticated via `X-API-Key` or `api_key` parameter)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/config/{project_slug}/{env_slug}` | Fetch flat configs payload (Uses Redis cache-aside). |
| `GET` | `/api/v1/config/{project_slug}/{env_slug}/{key}` | Fetch single config value. |
| `GET` | `/api/v1/config/{project_slug}/{env_slug}/stream` | Subscribe to real-time configuration Server-Sent Events (SSE). |

---

## 🖥️ Frontend Design & Components

The frontend is built using **React + Vite** and utilizes custom CSS styles optimized for a dark dashboard experience.

*   **Design Aesthetics**: Incorporates glassmorphic overlays, vibrant gradients (purple and blue accents), smooth animations, modern typography (Outfit Font), and structured data tables.
*   **Security Masking**: Configs marked as `is_secret` hide plain values behind a secure mask in list dashboards to restrict visual exposure.
*   **Dynamic Client-side Events**: App listens for `config_updated` SSE stream payloads. When an event is pushed, it updates state and executes a row highlighting animation on the UI table to signal real-time synchronization.

---

## ⚙️ Local Setup & Verification

### 1. Requirements
*   **Docker Desktop** (running on local machine)
*   **Node.js 18+**

### 2. Startup Command
Spin up PostgreSQL, Redis, and the FastAPI API service:
```bash
docker compose up -d --build
```

Spin up the React development server:
```bash
cd frontend
npm install
npm run dev
```
*   **API Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
*   **Frontend UI**: [http://localhost:5173/](http://localhost:5173/)

### 3. Verification Tests
Execute the comprehensive end-to-end integration test runner:
```bash
docker compose exec api python verify_api.py
```
This tests user creation, login, project configuration, API key generation, config delivery cache-aside, updates invalidation, and SSE real-time stream delivery.

---

## ☁️ Production GCP Deployment Architecture

For scalable production workloads, the system utilizes GCP serverless resources:

```mermaid
graph TD
    subgraph "Public Internet"
        Browser["🌐 Developer Dashboard"]
        ClientApps["📱 Client Applications"]
    end

    subgraph "Google Cloud Platform"
        LB["☁️ Cloud Load Balancer"]
        
        subgraph "Cloud Run (Serverless Web App)"
            API1["gcm-api (Instance 1)"]
            API2["gcm-api (Instance 2)"]
            APIN["gcm-api (Instance N)"]
            UIServe["gcm-ui (Static CDN Asset Server)"]
        end

        subgraph "Managed Services"
            CloudSQL[("🐘 Cloud SQL<br/>PostgreSQL 16")]
            Memorystore[("⚡ Cloud Memorystore<br/>Redis Server")]
        end
    end

    Browser --> LB
    ClientApps --> LB
    LB --> UIServe
    LB --> API1
    LB --> API2
    LB --> APIN
    API1 --> CloudSQL
    API1 --> Memorystore
    API2 --> CloudSQL
    API2 --> Memorystore
    APIN --> CloudSQL
    APIN --> Memorystore
```

*   **Ingress Layer (Cloud Load Balancer)**: Serves SSL termination, distributes traffic, and manages horizontal API routing.
*   **Compute Layer (Cloud Run)**: Hosts both API services and front-end SPA static build directories in autoscaling, stateless containers.
*   **State Layer (Cloud SQL)**: Highly available, replicated PostgreSQL database acting as the primary source of truth.
*   **Caching Layer (Cloud Memorystore)**: Serves as the high-speed Redis server for caching configurations and acting as the horizontal SSE Pub/Sub channel hub across all Cloud Run instances.
