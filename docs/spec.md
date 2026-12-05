# CrawlForge

## Project Documentation and Product Specification

**Status:** Initial project specification\
**Project type:** Open-source web scraping infrastructure and
observability platform\
**Proposed architecture:** Modular monolith\
**Primary language:** Python\
**License:** To be selected before public release

------------------------------------------------------------------------

## 1. Overview

CrawlForge is a developer-focused platform for building, running,
managing, and observing reliable web data extraction workflows.

It brings together an asynchronous scraping engine, proxy-pool
management, job orchestration, anti-bot challenge observability, and
operational analytics. Its purpose is to make scraping systems easier to
operate, diagnose, and extend.

CrawlForge is intended first as a useful open-source developer tool. Its
architecture should leave room for a future hosted service, managed
integrations, team features, and other commercial offerings without
making those paid capabilities a requirement for the open-source core.

### 1.1 Problem statement

Developers building scraping systems often have to assemble and maintain
several separate pieces:

-   HTTP clients and browser automation.
-   Proxy configuration and health checks.
-   Concurrency, retries, and scheduling.
-   Detection of rate limits and access-denied responses.
-   Logging, monitoring, and performance reporting.
-   Repeatable local development and deployment environments.

When these concerns are implemented independently, operational
complexity increases. Failures can be difficult to diagnose, proxy
quality can vary, and teams may lack a clear view of scraping
performance.

CrawlForge aims to provide a cohesive, extensible foundation for these
tasks.

### 1.2 Product goals

1.  Provide a reusable Python scraping engine for HTTP and browser-based
    extraction.
2.  Make proxy pools measurable and manageable.
3.  Orchestrate scraping jobs with controlled concurrency and reliable
    failure handling.
4.  Detect and explain common anti-bot and access-related responses.
5.  Expose functionality through a documented API.
6.  Provide useful operational visibility through a dashboard.
7.  Make local setup, testing, and self-hosting straightforward.
8.  Maintain a clean open-source codebase that external developers can
    understand and contribute to.

### 1.3 Non-goals

The initial project is not intended to:

-   Guarantee access to any third-party website.
-   Circumvent CAPTCHAs, authentication, paywalls, or other access
    controls.
-   Evade website security systems or conceal abusive traffic.
-   Provide residential proxy services or sell proxy access.
-   Promise that a particular scraping workflow will work on every
    target.
-   Collect or store scraped personal data by default.

CrawlForge should support responsible data collection, respect
applicable laws and site terms, and provide controls for rate limits and
domain policies.

------------------------------------------------------------------------

## 2. Target users and use cases

### 2.1 Target users

-   Independent developers building data extraction tools.
-   Data engineers maintaining recurring collection pipelines.
-   Research teams collecting permitted public web data.
-   Small companies operating internal scraping workflows.
-   Developers who need visibility into proxy and request reliability.

### 2.2 Example use cases

-   Collecting structured information from a site that permits automated
    access.
-   Running scheduled extraction jobs against approved domains.
-   Comparing the reliability and latency of configured proxies.
-   Identifying whether a failed request was caused by a timeout, rate
    limit, access denial, or browser challenge.
-   Reviewing historical job performance and failure trends.
-   Testing extraction logic against local fixtures or controlled test
    websites.

------------------------------------------------------------------------

## 3. Product principles

CrawlForge should be developed according to these principles:

**Reliability over feature count:** A small set of well-tested
capabilities is more valuable than many incomplete features.

**Observable by default:** Jobs, requests, proxy checks, and failures
should produce structured operational information.

**Safe defaults:** Concurrency and request rates should be conservative
and configurable. Domain policies should be explicit.

**Modular design:** Each major capability should have a clear boundary
and interface.

**Developer experience:** Installation, configuration, examples, error
messages, and documentation are part of the product.

**Extensibility:** New proxy providers, extraction strategies, storage
backends, and monitoring integrations should be addable without
rewriting the core.

**Reproducibility:** Tests and demonstrations should work in a
controlled environment and should not depend on access to arbitrary
third-party websites.

------------------------------------------------------------------------

## 4. Proposed technology stack

The following stack is a starting proposal. Specific versions should be
selected and pinned during implementation.

  -----------------------------------------------------------------------
  Area                    Proposed technology     Responsibility
  ----------------------- ----------------------- -----------------------
  Core runtime            Python                  Scraping and
                                                  orchestration logic

  HTTP client             HTTPX                   Asynchronous HTTP
                                                  requests

  Browser automation      Playwright              JavaScript-rendered
                                                  pages and browser
                                                  workflows

  API                     FastAPI                 HTTP API and OpenAPI
                                                  documentation

  Database                PostgreSQL              Persistent jobs,
                                                  events, and
                                                  configuration

  Cache and broker        Redis                   Queue support and
                                                  short-lived
                                                  coordination data

  Task execution          Celery or an evaluated  Background job
                          alternative             execution

  Dashboard               Next.js and React       Operational user
                                                  interface

  Containers              Docker and Docker       Reproducible local
                          Compose                 environment

  Testing                 Pytest                  Unit and integration
                                                  tests

  Code quality            Ruff and a type checker Formatting, linting,
                                                  and static checks
  -----------------------------------------------------------------------

### 4.1 Technology selection notes

-   Keep the scraping engine usable independently of the dashboard.
-   Avoid coupling core business logic to FastAPI route handlers.
-   Use asynchronous interfaces where they provide a clear benefit.
-   Choose one background-task approach after validating operational
    complexity.
-   Pin dependencies and document supported Python and Node.js versions.
-   Reassess stack choices if a simpler option meets the same
    requirements.

------------------------------------------------------------------------

## 5. System architecture

### 5.1 Architectural approach

The initial release should use a **modular monolith**. The API,
scheduler, scraping engine, proxy manager, and detection logic can be
deployed together initially while remaining separated by module
boundaries.

This avoids premature microservice complexity while keeping the system
structured enough to split services later if scale or independent
deployment needs justify it.

### 5.2 High-level components

1.  **API layer:** Accepts job requests, validates input, exposes job
    and proxy management endpoints.
2.  **Application layer:** Coordinates use cases and enforces business
    rules.
3.  **Scraping engine:** Executes HTTP or browser-based extraction.
4.  **Proxy manager:** Stores proxy configurations, checks health, and
    selects eligible proxies.
5.  **Orchestrator:** Schedules work, applies concurrency limits, and
    manages retries and job state.
6.  **Detection and diagnostics:** Classifies response outcomes and
    records challenge signals.
7.  **Persistence layer:** Stores jobs, events, proxy health history,
    and configuration.
8.  **Dashboard:** Presents jobs, proxy health, failures, and analytics.

### 5.3 Conceptual request flow

``` text
User / Dashboard / API Client
              |
              v
          FastAPI
              |
              v
      Application Services
              |
              v
       Job Orchestrator
              |
       +------+------+
       |             |
       v             v
  Proxy Manager   Job Queue
       |             |
       +------+------+
              |
              v
       Scraping Engine
        /          \
       v            v
    HTTPX        Playwright
       \            /
        v          v
       Response and Outcome
              |
              v
     Detection and Diagnostics
              |
              v
      Database / Event Records
              |
              v
       Dashboard and Reports
```

This is a conceptual flow, not a final deployment diagram. The
implementation should define exact synchronous and asynchronous
boundaries.

### 5.4 Suggested repository structure

``` text
crawlforge/
├── backend/
│   ├── pyproject.toml
│   └── crawlforge/
│       ├── __init__.py
│       ├── api/
│       │   ├── routes/
│       │   └── dependencies.py
│       ├── application/
│       │   ├── jobs/
│       │   └── proxies/
│       ├── core/
│       │   ├── config.py
│       │   ├── logging.py
│       │   └── exceptions.py
│       ├── scraping/
│       │   ├── http/
│       │   ├── browser/
│       │   └── extraction/
│       ├── proxies/
│       │   ├── models.py
│       │   ├── health.py
│       │   └── selection.py
│       ├── detection/
│       │   ├── classifiers.py
│       │   └── diagnostics.py
│       ├── orchestration/
│       ├── analytics/
│       ├── persistence/
│       └── main.py
├── dashboard/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── docs/
│   ├── architecture.md
│   ├── configuration.md
│   ├── api.md
│   └── development.md
├── examples/
├── docker/
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
└── LICENSE
```

The exact structure may change as implementation reveals better
boundaries. Avoid creating empty modules solely to match this tree.

------------------------------------------------------------------------

## 6. Functional requirements

### 6.1 Scraping engine

The engine should:

-   Support asynchronous HTTP requests through HTTPX.
-   Support browser-based extraction through Playwright.
-   Accept a target URL and an explicit extraction configuration.
-   Support configurable request timeouts.
-   Support configurable headers where appropriate.
-   Return a consistent result format across supported engines.
-   Capture response status, duration, final URL, and relevant metadata.
-   Handle network errors and browser failures without crashing the
    worker.
-   Allow extraction logic to be tested independently from network
    execution.

**Initial acceptance criteria**

-   A developer can run an HTTP extraction against a controlled test
    server.
-   A developer can run a browser extraction against a controlled
    JavaScript test page.
-   Both engines return a documented result structure.
-   Timeouts and network errors are represented as structured outcomes.
-   Tests do not require scraping arbitrary external websites.

### 6.2 Proxy management

The proxy manager should:

-   Register and remove proxy configurations.
-   Support documented proxy schemes supported by the chosen HTTP and
    browser clients.
-   Store credentials securely and avoid exposing secrets in API
    responses or logs.
-   Run configurable health checks against an approved test endpoint.
-   Record latency, check time, and success or failure.
-   Calculate a transparent health score from documented measurements.
-   Mark unreliable proxies as unavailable or quarantined.
-   Select eligible proxies according to a documented strategy.
-   Allow proxy use to be disabled.

**Initial acceptance criteria**

-   A proxy can be added and listed without revealing its secret.
-   Health checks update proxy status and history.
-   Unhealthy proxies are excluded from normal selection.
-   Selection behaviour is deterministic in unit tests.
-   Proxy failures are visible in job diagnostics.

### 6.3 Job orchestration

The orchestrator should:

-   Create, start, cancel, and inspect jobs.
-   Track states such as `pending`, `queued`, `running`, `succeeded`,
    `failed`, and `cancelled`.
-   Apply configurable concurrency limits.
-   Apply bounded retry policies with exponential backoff and jitter.
-   Respect configured per-domain request limits.
-   Persist enough state to diagnose failures.
-   Prevent accidental duplicate execution where practical.
-   Recover or clearly mark interrupted jobs after worker restarts.

Retries must be bounded. A retry should not be used to ignore a site's
explicit access restrictions or to continue sending requests after a
policy limit has been reached.

### 6.4 Anti-bot and response observability

The detection module should classify observable outcomes, not attempt to
defeat access controls.

It should identify and record signals such as:

-   HTTP 403 access-denied responses.
-   HTTP 429 rate-limit responses.
-   CAPTCHA or challenge-page indicators.
-   Connection and DNS failures.
-   Request timeouts.
-   Unexpected redirects.
-   Empty or structurally unexpected responses.

Each diagnostic should include:

-   A machine-readable category.
-   The evidence used for classification.
-   The affected job and request.
-   A timestamp.
-   A safe suggested next step, such as slowing down, checking
    permissions, or reviewing configuration.

Detection should be conservative. A status code or page marker is a
signal, not proof of the exact cause.

### 6.5 API

The API should provide versioned endpoints for:

-   Health and readiness checks.
-   Job creation and inspection.
-   Job cancellation.
-   Job event retrieval.
-   Proxy registration and listing.
-   Proxy health history.
-   Summary analytics.

The API should use request validation, consistent error responses,
pagination for collections, and generated OpenAPI documentation.

Authentication and authorization requirements must be decided before
exposing the service beyond a trusted local environment. The initial
development server should not be treated as a secure public multi-user
service.

### 6.6 Dashboard

The dashboard should provide:

-   An overview of recent jobs.
-   Job status and execution history.
-   Success and failure summaries.
-   Proxy health and latency information.
-   Diagnostic categories and recent events.
-   Job detail views.
-   Basic filtering by status and time range.

The dashboard should clearly distinguish measured facts from estimates
or derived scores.

### 6.7 Analytics

Initial analytics may include:

-   Total jobs in a selected period.
-   Request success and failure counts.
-   Average and percentile response times where enough samples exist.
-   Proxy health history.
-   Counts of rate-limit and challenge signals.
-   Job duration and retry counts.

Analytics must document their time window, aggregation method, and
treatment of missing data.

------------------------------------------------------------------------

## 7. Data model proposal

The following entities are an initial logical model. Exact columns,
indexes, constraints, and relationships should be finalized during
database design.

### 7.1 Job

Represents a scraping task.

Potential fields:

-   `id`
-   `name`
-   `target_url`
-   `engine`
-   `status`
-   `configuration`
-   `created_at`
-   `started_at`
-   `completed_at`
-   `attempt_count`
-   `error_summary`

### 7.2 Request event

Represents an individual request or browser navigation performed as part
of a job.

Potential fields:

-   `id`
-   `job_id`
-   `proxy_id` (nullable)
-   `requested_url`
-   `status_code` (nullable)
-   `outcome_category`
-   `duration_ms`
-   `created_at`
-   `metadata`

Avoid storing response bodies by default. If body capture is later
supported, it should be opt-in, bounded, access-controlled, and subject
to retention rules.

### 7.3 Proxy

Represents a configured proxy endpoint.

Potential fields:

-   `id`
-   `name`
-   `scheme`
-   `host`
-   `port`
-   `credential_reference`
-   `enabled`
-   `status`
-   `created_at`
-   `updated_at`

Secrets should be stored using an appropriate secret-management
mechanism or encrypted storage, never as plaintext in logs or API
output.

### 7.4 Proxy health check

Represents one proxy measurement.

Potential fields:

-   `id`
-   `proxy_id`
-   `checked_at`
-   `success`
-   `latency_ms`
-   `failure_category`
-   `details`

### 7.5 Diagnostic event

Represents a classified issue or noteworthy signal.

Potential fields:

-   `id`
-   `job_id`
-   `request_event_id`
-   `category`
-   `confidence`
-   `evidence_summary`
-   `created_at`

Do not store unnecessary personal information or sensitive page content
in diagnostic records.

------------------------------------------------------------------------

## 8. Configuration

Configuration should come from environment variables or a validated
configuration file. A `.env.example` should document names and safe
development defaults without containing real credentials.

Illustrative configuration:

``` dotenv
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=8000

DATABASE_URL=postgresql://crawlforge:crawlforge@localhost:5432/crawlforge
REDIS_URL=redis://localhost:6379/0

DEFAULT_REQUEST_TIMEOUT_SECONDS=20
DEFAULT_MAX_CONCURRENCY=3
DEFAULT_MAX_RETRIES=2

LOG_LEVEL=INFO
```

These values are examples only. Production credentials must be generated
separately and supplied through a secure secret-management process.

Configuration validation should fail early with clear messages when
required values are missing or invalid.

------------------------------------------------------------------------

## 9. Security, privacy, and responsible use

CrawlForge should be designed for authorized and responsible data
collection.

### 9.1 Domain policy controls

Before executing a job, the system should support policy checks for:

-   Allowed and disallowed domains.
-   Per-domain concurrency.
-   Per-domain request rates.
-   Job time limits.
-   Explicit operator approval where required.

Robots.txt can be used as one input to an operator's collection policy,
but it is not a substitute for reviewing applicable law, terms,
permissions, and other access requirements.

### 9.2 SSRF and URL validation

Because users may submit URLs, the system must guard against server-side
request forgery (SSRF).

At minimum:

-   Reject unsupported URL schemes.
-   Validate and normalize hostnames.
-   Block loopback, private, link-local, and other prohibited address
    ranges by default.
-   Re-check resolved addresses to reduce DNS-rebinding risk.
-   Restrict redirects and validate every redirect destination.
-   Apply network-level egress controls in deployed environments.
-   Make any exceptional internal-network access an explicit, restricted
    administrative configuration.

### 9.3 Credentials and secrets

-   Never commit credentials.
-   Never log proxy passwords, tokens, or authorization headers.
-   Redact secrets from errors and diagnostics.
-   Restrict access to proxy configuration.
-   Use encryption or a secret manager for stored credentials.
-   Rotate exposed credentials promptly.

### 9.4 Data retention

-   Store only the data needed for job execution and diagnostics.
-   Define retention periods for job events and health history.
-   Provide a way to delete old job records.
-   Avoid collecting personal or sensitive data unless there is a
    documented, lawful need.
-   Document whether and where response content is stored.

### 9.5 Rate limiting and access controls

-   Use conservative defaults.
-   Stop or pause when a target returns a rate-limit or access-denied
    signal according to configured policy.
-   Do not implement CAPTCHA solving, credential attacks, stealth
    fingerprint spoofing, or access-control circumvention as project
    features.
-   Require authentication before exposing management endpoints to
    untrusted networks.

------------------------------------------------------------------------

## 10. Testing strategy

Testing should be layered.

### 10.1 Unit tests

Test isolated logic such as:

-   Proxy scoring.
-   Proxy selection.
-   Retry calculations.
-   Job state transitions.
-   Response classification.
-   URL and domain policy validation.
-   Configuration validation.

### 10.2 Integration tests

Test interactions between:

-   API and application services.
-   Application services and database.
-   Orchestrator and queue.
-   Scraping engine and proxy manager.
-   Worker and persistence layer.

### 10.3 Controlled end-to-end tests

Create local test fixtures or a small controlled test server that can
simulate:

-   Normal HTML responses.
-   JavaScript-rendered content.
-   HTTP 403 and 429 responses.
-   CAPTCHA-like challenge pages.
-   Delayed responses and timeouts.
-   Redirects.
-   Connection failures.

Tests should be deterministic and should not depend on a third-party
website remaining available.

### 10.4 Quality gates

Before merging or publishing:

-   Automated tests pass.
-   Linting and formatting checks pass.
-   Type checks pass where configured.
-   No secrets are committed.
-   Docker-based setup is verified.
-   Documentation examples are checked.
-   Dependency and security checks are reviewed.

------------------------------------------------------------------------

## 11. Development roadmap

The roadmap is organized around usable milestones. Feature scope can be
adjusted after the architecture and requirements are validated.

### Milestone 0 --- Discovery and specification

-   Review comparable open-source tools.
-   Validate target users and use cases.
-   Finalize the MVP scope.
-   Confirm technology choices.
-   Define initial API contracts and data model.

**Exit criteria:** Reviewed product requirements and architecture
documents.

### Milestone 1 --- Project foundation

-   Create repository and Python package.
-   Add configuration and structured logging.
-   Add database connectivity and migrations.
-   Add Docker Compose development environment.
-   Set up test and lint workflows.

**Exit criteria:** A new contributor can start the development
environment and run the test suite.

### Milestone 2 --- Scraping engine

-   Implement HTTPX adapter.
-   Implement Playwright adapter.
-   Define common result and error models.
-   Add extraction examples.
-   Add unit and controlled integration tests.

**Exit criteria:** Both engines can execute documented local examples
and return consistent outcomes.

### Milestone 3 --- Proxy intelligence

-   Implement proxy configuration models.
-   Implement safe credential handling.
-   Add health checks and history.
-   Add health scoring and selection.
-   Add failure and quarantine behaviour.

**Exit criteria:** Proxy health and selection work with controlled test
proxies, including simulated failures.

### Milestone 4 --- Job orchestration

-   Implement job lifecycle.
-   Add queue and workers.
-   Add concurrency controls.
-   Add bounded retries and cancellation.
-   Add persisted request events.

**Exit criteria:** Jobs can be created, executed, inspected, and
recovered or clearly marked after interruption.

### Milestone 5 --- Diagnostics and analytics

-   Implement response classification.
-   Add diagnostic event storage.
-   Add job and proxy summaries.
-   Document confidence and aggregation rules.

**Exit criteria:** Common failure scenarios produce useful, testable
diagnostics.

### Milestone 6 --- API and dashboard

-   Expose versioned API endpoints.
-   Add API authentication appropriate to the deployment model.
-   Build job and proxy views.
-   Add operational summaries and filters.

**Exit criteria:** A developer can manage and inspect the supported
workflows through documented interfaces.

### Milestone 7 --- Release readiness

-   Complete integration and end-to-end tests.
-   Review SSRF and secret-handling protections.
-   Verify Docker setup from a clean environment.
-   Complete documentation and examples.
-   Select and add an open-source license.
-   Publish a tagged release.

**Exit criteria:** A new developer can install, run, test, and
understand the project using the repository documentation.

------------------------------------------------------------------------

## 12. Open-source project standards

The public repository should include:

-   A clear README with purpose, features, status, and quick start.
-   A license selected by the project owner.
-   Contribution instructions.
-   A code of conduct.
-   Issue templates and pull-request guidance where useful.
-   A changelog or release notes.
-   CI checks for tests and code quality.
-   Architecture and configuration documentation.
-   Working examples that can be reproduced.

Issues should distinguish planned features from implemented features.
The README must not claim that functionality exists until it is
implemented and tested.

### 12.1 Contribution workflow

1.  Open or select an issue.
2.  Discuss significant design changes before implementation.
3.  Create a focused branch.
4.  Add or update tests.
5.  Run formatting, linting, type checks, and tests.
6.  Update documentation.
7.  Submit a pull request describing the change and its verification.

------------------------------------------------------------------------

## 13. Commercial evolution

Commercial possibilities should be explored only after the open-source
core provides real value and has been validated by users.

Possible future offerings include:

-   Hosted job execution.
-   Managed team workspaces.
-   Shared dashboards and alerting.
-   Extended retention and analytics.
-   Managed integrations with approved proxy providers.
-   Higher-scale worker deployment and operational support.

The project should avoid artificial limitations that make the
open-source version unusable. Any future paid features should be clearly
separated and documented.

Potential business models are hypotheses, not guaranteed revenue
opportunities. They should be validated through user interviews and real
usage.

------------------------------------------------------------------------

## 14. Risks and mitigations

  -----------------------------------------------------------------------
  Risk                                Mitigation
  ----------------------------------- -----------------------------------
  Scope becomes too large             Deliver milestone-based
                                      functionality and keep the MVP
                                      focused

  Proxy quality varies                Measure health and expose
                                      transparent metrics

  Third-party sites change            Use controlled fixtures and make
                                      extraction logic configurable

  Browser workers consume substantial Set worker limits, timeouts, and
  resources                           resource controls

  SSRF or unsafe URL handling         Validate URLs, redirects, DNS
                                      results, and network egress

  Secrets leak into logs or           Centralize redaction and secret
  repository                          handling; scan commits

  Queue or database outages           Define retries, health checks, and
                                      clear job failure states

  Dashboard delays core delivery      Build it after the backend
                                      workflows are stable

  Unclear product differentiation     Validate real developer pain points
                                      before expanding features
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 15. Definition of a successful first release

The first public release should meet all of the following:

-   A developer can install CrawlForge from the documented instructions.
-   The service starts using the documented local environment.
-   HTTP scraping works against a controlled test target.
-   Browser scraping works against a controlled JavaScript test target.
-   Jobs have observable lifecycle states.
-   Proxy health checks and selection work with test proxies.
-   Common access and rate-limit signals are classified and recorded.
-   Failures are diagnosable from structured events.
-   Automated tests pass in CI.
-   The project has clear security and responsible-use documentation.
-   Examples are reproducible.
-   The README accurately describes implemented functionality.

A polished dashboard is valuable, but it should not take priority over a
reliable, tested core.

------------------------------------------------------------------------

## 16. Immediate next steps

Before implementation begins, the project owner and contributors should
confirm:

1.  **MVP scope:** Whether the first release includes the dashboard or
    focuses on the backend first.
2.  **Execution model:** The selected queue and worker approach.
3.  **Authentication:** Whether the initial API is local-only or
    supports authenticated users.
4.  **Proxy support:** Which proxy protocols and configuration formats
    are required initially.
5.  **License:** The license that best fits the project's goals.
6.  **Supported environments:** Python, Node.js, PostgreSQL, and Redis
    versions.
7.  **Release criteria:** The exact features that must be implemented
    and tested for version `0.1.0`.

Recommended immediate sequence:

1.  Finalize the MVP and acceptance criteria.
2.  Create the repository skeleton and development environment.
3.  Implement configuration, logging, database setup, and CI.
4.  Build and test the HTTP scraping engine before adding more
    infrastructure.

------------------------------------------------------------------------

## 17. Project positioning

**Short description**

CrawlForge is an open-source web scraping infrastructure and
observability platform for managing extraction jobs, proxy health, and
scraping diagnostics.

**Long description**

CrawlForge gives developers a modular foundation for reliable,
observable web data extraction. It combines asynchronous HTTP and
browser-based scraping, proxy health management, job orchestration, and
anti-bot response diagnostics in a self-hostable platform designed for
extension.

**Guiding statement**

Build a tool developers can run, inspect, test, trust, and contribute
to---not just a repository that looks impressive.

------------------------------------------------------------------------

*This document is the initial project specification. It describes
proposed behaviour and architecture; it is not evidence that the
features have already been implemented. Update the status, decisions,
and acceptance criteria as the project evolves.*
