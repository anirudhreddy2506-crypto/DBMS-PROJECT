# Project Abstract — CineLibrary

**Project Title:** CineLibrary — Multi-Role Film Library and Lending Management System  
**Academic Domain:** Database Management Systems (DBMS)  
**Technology Stack:** Python 3, Flask 3.0, MySQL 8.0 (InnoDB), Flask-Login, Werkzeug, Bootstrap 5.3, Chart.js  

---

### Executive Summary

Modern institutional film libraries, academic media archives, and commercial cinematic lending hubs face complex operational demands that bridge traditional physical inventory management with contemporary digital rights and streaming access. Traditional library software systems are typically designed for print literature, failing to model the multifaceted relational reality of cinema: multi-contributor artistic credits (directors, screenwriters, cast members), multi-studio co-productions and distribution agreements, multi-format physical inventory (DVD, Blu-ray, 4K Ultra HD), patron subscription tiers, and concurrency-capped digital streaming licensing.

**CineLibrary** is a production-grade, enterprise-ready relational database management system designed and engineered to address these challenges holistically. Developed across seven iterative phases, CineLibrary integrates a normalized MySQL 8.0 relational backend with a responsive, glassmorphic Python Flask web application.

The core database architecture encompasses **13 fully normalized base tables** (satisfying 3NF and BCNF), **12 analytical views**, **7 stored procedures**, and sophisticated **database-level triggers and constraints**. CineLibrary implements strict ACID transactional guarantees:
- **Physical Lending Concurrency:** Employs row-level pessimistic locking (`SELECT ... FOR UPDATE`) and database triggers (`trg_before_loan_insert`, `trg_after_loan_insert`, `trg_after_loan_update`) to prevent double-borrowing race conditions when multiple patrons or circulation desks attempt simultaneous checkouts.
- **Digital Access & License Concurrency:** Solves the digital over-subscription challenge by enforcing real-time transactional capacity checks and mutual exclusion locks on digital editions, preventing simultaneous requests from exceeding contracted license thresholds.
- **Multi-Tenant Studio Intelligence:** Enforces strict row-level security and tenant isolation for film studio executives, allowing studios to inspect film utilization analytics and loan velocity while preventing cross-studio espionage and masking customer Personally Identifiable Information (PII).
- **Enterprise Security & Role-Based Access Control:** Implements cryptographically secure password hashing (PBKDF2-SHA256 via Werkzeug), session security, custom double-submit CSRF protection, SQL injection immunity via parameterized queries, and granular RBAC decorators across four distinct user roles: Administrator, Circulation Staff, Customer/Patron, and Studio Representative.

Comprehensive automated testing across all seven development phases achieves **100% test passing (74/74 unit and integration tests)**, validating end-to-end user journeys, transactional atomicity, concurrency race conditions, database integrity, and report accuracy. CineLibrary stands as a complete, robust demonstration of relational database design, query optimization, and secure web application engineering.
