# Security & Reliability Assumptions — Prototype 001

## Implemented Protections (Local Proof of Concept)
1. **Localhost Binding**: Both FastAPI (`127.0.0.1:8000`) and Vite (`127.0.0.1:5173`) bind exclusively to loopback by default.
2. **Restrictive CORS**: `CORSMiddleware` allows only configured localhost origins (`GET`, `POST`, `OPTIONS`) with `allow_credentials=False`.
3. **Parameterized SQL Queries**: All persistence uses SQLAlchemy 2.0 ORM/Core bound parameters; zero string-interpolated SQL statements exist.
4. **Strict Boundary Validation**: Pydantic v2 schemas enforce field lengths, enumerations, and `extra="forbid"` on write requests; geospatial validators enforce finite WGS84 bounds and closed polygon rings.
5. **Upload Size & Type Guards**: Acquisition enforces a 5 MiB byte ceiling (`HTTP 413`), UTF-8 decoding, and strict format whitelisting (`csv`, `json`, `geojson`); imported files are parsed strictly as passive data structures and never executed.
6. **Safe UI Rendering**: React JSX escapes imported text strings automatically; `dangerouslySetInnerHTML` is never used.
7. **Error Sanitization**: Global FastAPI exception handling logs stack traces locally while returning generic error messages to HTTP clients.
8. **Zero Committed Secrets**: No API keys, credentials, or proprietary tokens are stored or required.

## Future Requirements Before Any Multi-User or Operational Deployment
This prototype **does not** claim production security. Prior to non-local or multi-analyst use, the platform requires:
- **Authentication & Authorisation**: Mutual TLS and OIDC/SAML integration with strict Role-Based / Attribute-Based Access Control (separating read-only analysts, data importers, and authorised verification reviewers).
- **Cryptographic Audit Integrity**: Signed hash-chained `review_audit_records` anchored to hardware/HSM keys so actor attributions cannot be forged via direct DB access.
- **Encryption at Rest & in Transit**: TLS 1.3 everywhere and encrypted PostgreSQL/PostGIS volumes.
- **Sandboxed Ingestion Workers**: Isolated parser containers with resource quotas for untrusted large geospatial files (COG/GeoPackage).
