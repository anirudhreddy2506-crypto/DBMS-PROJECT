# Problem Statement — CineLibrary

## 1. The Core Challenge

Institutional film archives, academic cinema departments, and public cultural media centers struggle to manage the dual complexities of physical media lending and digital streaming access within a unified software ecosystem. Traditional Library Information Systems (ILS) are fundamentally oriented around book collections (monographs, ISBNs, individual authors) and fail to capture the multi-dimensional relational nature of cinematic media.

---

## 2. Specific Technical & Operational Pain Points

### A. Complex Many-to-Many Relationships
- **Film Credits & Contributors:** A movie is not authored by a single person. It is created through the collaboration of directors, writers, producers, lead actors, and technical crew. Furthermore, a single artist may direct one film, act in another, and write a third. Without proper junction tables and composite keys, duplicate contributor records and attribution anomalies inevitably proliferate.
- **Multi-Studio Productions:** Movies are frequently co-produced and distributed by multiple independent studios across different territorial markets. Modeling this requires many-to-many associations that preserve the specific commercial role of each studio (producer, domestic distributor, international distributor).

### B. Physical Media Multiplicity & Condition Tracking
- One cinematic work (e.g., *Inception*) may have dozens of physical copies distributed across DVD, standard Blu-ray, and 4K Ultra HD discs.
- Each physical copy possesses an independent lifecycle: acquisition date, unique barcode identifier, current condition (mint, good, worn, damaged), and circulation status.
- Calculating real-time copy availability requires cross-referencing copy status with ongoing unreturned loans and maintenance holds.

### C. The Physical Concurrency Race Condition (Double-Borrowing)
- In a busy library environment with multiple desk attendants and customer self-service kiosks, two patrons may simultaneously attempt to borrow the exact same physical disc.
- In systems relying on naive `SELECT` followed by `INSERT` queries without transactional locking, both requests may observe the item as available, resulting in conflicting, unfulfillable loan records and catastrophic data corruption.

### D. Digital Streaming Rights & Concurrent License Capping
- Digital media acquisition is governed by strict digital rights contracts. Unlike physical copies, a digital file cannot be physically held.
- Rights contracts specify active licensing date windows (start and expiration dates) and strict **concurrency caps** (e.g., at most 3 simultaneous active streams).
- If two patrons request streaming access when only one license slot remains, both requests could be granted concurrently unless the database employs mutual exclusion locking at the transaction layer.

### E. Data Privacy & Partner Tenant Isolation
- Commercial studio partners require access to lending velocity and streaming statistics to audit royalty streams and gauge audience engagement.
- However, studios must be strictly isolated to their own film catalog. Under no circumstances should Studio A observe confidential data belonging to Studio B, nor should commercial partners have access to customer Personally Identifiable Information (PII) such as patron names, addresses, or phone numbers.

### F. Membership Tier Enforcement & Overdue Recovery
- Patrons operate under tiered subscription plans (e.g., Basic, Premium, VIP) that govern maximum concurrent active loans (e.g., 2, 5, or 10 loans) and lending durations.
- Overdue loans incur financial penalties and suspend patron borrowing privileges until resolved. Enforcing these constraints requires atomic verification at the moment of checkout.

---

## 3. The Need for a Relational DBMS Solution

Spreadsheets, document stores, and poorly normalized database schemas cannot provide the mathematical rigor, ACID transaction guarantees, or referential integrity required to solve these problems. CineLibrary establishes that a properly normalized relational schema, coupled with row-level pessimistic locking, triggers, and parameterized queries, provides the definitive architectural solution to these complex domain challenges.
