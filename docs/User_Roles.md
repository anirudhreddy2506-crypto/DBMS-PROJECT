# User Roles & Security Access Matrix — CineLibrary

## 1. Role-Based Access Control (RBAC) Architecture

CineLibrary implements granular, server-side Role-Based Access Control. Role definitions are stored in the relational database table `account_roles` using composite primary keys `(account_id, role)`. This architecture supports **multi-role accounts**, enabling a user to possess combinations of privileges (e.g., a Staff member who also holds a Customer borrowing profile).

Permissions are enforced on the backend via Python decorators:
- `@login_required`: Enforces authenticated session existence.
- `@roles_required(*roles)`: Enforces that the current authenticated user possesses at least one of the declared authorized roles; aborts with HTTP 403 Forbidden otherwise.

---

## 2. CineLibrary User Roles

### 1. `admin` (System Administrator)
- **Authority:** Full governance over database entities, user accounts, security roles, system configuration, catalogue additions/edits, physical barcode generation, digital license contracting, and aggregate reporting.
- **Primary Dashboard:** `/admin/dashboard`
- **Permissions:**
  - Create, view, edit, and archive film titles.
  - Create and manage creative contributors and film credit linkages.
  - Create and manage production studios and studio-film relationships.
  - Inspect, grant, and revoke user roles across accounts.
  - Manage physical copies (status modifications, retiring damaged media).
  - Configure digital editions, set license dates, and adjust concurrency limits.
  - Access global circulation and digital streaming analytics with CSV data exports.

### 2. `staff` (Circulation Operations Desk)
- **Authority:** Day-to-day front-desk operations, patron circulation workflows, inventory handling, and delinquency management.
- **Primary Dashboard:** `/staff/dashboard`
- **Permissions:**
  - Create, renew, and suspend customer memberships.
  - Perform barcode-based physical copy checkouts with automatic patron eligibility checks.
  - Process disc returns, calculate overdue durations, and record late fee assessments.
  - Inspect overdue loan queues and contact delinquent borrowers.
  - Inspect active digital licenses and administratively revoke digital grants if required.
  - Access physical circulation and overdue reports.
  - *Restricted from:* Creating or modifying user accounts, changing role assignments, or accessing studio partner intelligence.

### 3. `customer` (Library Patron)
- **Authority:** Self-service discovery, media borrowing status tracking, and digital streaming.
- **Primary Dashboard:** `/customer/dashboard`
- **Permissions:**
  - Self-register and manage personal account password.
  - Search and filter the film catalogue by title, genre, year, language, rating, and contributor.
  - View movie details and real-time physical copy availability across library stacks.
  - View active personal physical loans, due dates, and past borrowing history.
  - Request 48-hour digital streaming access for eligible titles within concurrent license capacities.
  - Access personal digital streaming library (`/digital/my-library`).
  - *Restricted from:* Accessing staff circulation desks, administrative panels, or other customers' loan histories (strict horizontal data isolation).

### 4. `studio_user` (Production Studio Partner Executive)
- **Authority:** Partner access to commercial film performance analytics strictly isolated to films produced or distributed by their linked studio.
- **Primary Dashboard:** `/studio/dashboard`
- **Permissions:**
  - View authorized film catalogue produced or distributed by their studio.
  - Inspect real-time lending velocity, monthly loan distributions, and digital streaming counts for their titles.
  - Export studio-specific performance metrics to CSV.
  - *Restricted from:* Viewing data belonging to rival studios (strict multi-tenant isolation; attempts yield HTTP 403 Forbidden).
  - *Privacy Protection:* Customer Personally Identifiable Information (PII) is strictly filtered out from all studio views.

---

## 3. Permissions Matrix

| Endpoint / Action | Admin | Staff | Customer | Studio User | Unauthenticated |
|---|:---:|:---:|:---:|:---:|:---:|
| **Public Catalogue Browse** (`/movies/catalogue`) | [YES] | [YES] | [YES] | [YES] | [YES] |
| **View Film Details** (`/movies/<id>`) | [YES] | [YES] | [YES] | [YES] | [YES] |
| **Self Registration & Login** (`/auth/*`) | [YES] | [YES] | [YES] | [YES] | [YES] |
| **Customer Portal** (`/customer/dashboard`) | [YES]* | [YES]* | [YES] | [NO] (403) | [NO] (302) |
| **Customer Digital Library** (`/digital/my-library`) | [YES]* | [YES]* | [YES] | [NO] (403) | [NO] (302) |
| **Circulation Desk** (`/loans/*`) | [YES] | [YES] | [NO] (403) | [NO] (403) | [NO] (302) |
| **Physical Checkout / Return** (`/loans/checkout`, `/loans/return`) | [YES] | [YES] | [NO] (403) | [NO] (403) | [NO] (302) |
| **Membership Management** (`/loans/memberships`) | [YES] | [YES] | [NO] (403) | [NO] (403) | [NO] (302) |
| **Digital Editions Administration** (`/digital/editions`) | [YES] | [YES] | [NO] (403) | [YES] (Filtered) | [NO] (302) |
| **Revoke Digital Grant** (`/digital/grants/revoke/*`) | [YES] | [YES] | [NO] (403) | [NO] (403) | [NO] (302) |
| **Admin Panel & Roles** (`/admin/*`) | [YES] | [NO] (403) | [NO] (403) | [NO] (403) | [NO] (302) |
| **Add / Edit Films** (`/movies/create`, `/movies/edit/*`) | [YES] | [NO] (403) | [NO] (403) | [NO] (403) | [NO] (302) |
| **Global Reports & CSV** (`/reports/*`) | [YES] | [YES] | [NO] (403) | [NO] (403) | [NO] (302) |
| **Studio Intelligence** (`/reports/studio?studio_id=X`) | [YES] | [NO] (403) | [NO] (403) | [YES] (Owned ID) | [NO] (302) |
| **Rival Studio Report Access** (`studio_id != assigned`) | [YES] | [NO] (403) | [NO] (403) | [NO] (403) | [NO] (302) |

*\*Admins and staff can access customer endpoints if their account also possesses a customer persona (`account_roles`).*
