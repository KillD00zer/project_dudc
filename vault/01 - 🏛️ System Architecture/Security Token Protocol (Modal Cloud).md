---
title: Security Token Protocol (Modal Cloud)
tags: [architecture, security, modal, token, anti-tamper]
related_files:
  - DUDC V3/core_gis/security.py
  - DUDC V3/server/handlers.py
  - DUDC V3/js/stage3.js
---

# 🔒 Security Token Protocol (Modal Cloud)

To prevent forgery of official cadastral certificates issued by the Dakahlia Utility Data Center, the system implements an **anti-tamper cryptographic security token protocol** hosted on a cloud-isolated microservice on Modal.com.

---

## 🏗️ Architecture & Isolation

```mermaid
sequenceDiagram
    participant User as 👤 Surveyor
    participant Frontend as 💻 Stage 3 UI
    participant Backend as ⚙️ Local Server (handlers.py)
    participant Modal as ☁️ Modal Cloud Security Service

    User->>Frontend: Click "اعتماد وتوثيق الشهادة"
    Frontend->>Backend: POST /api/confirm-issuance {parcel, applicant_name, center, coords, ...}
    alt Token does not exist
        Backend->>Backend: build_certificate_geojson_feature(parcel)
        Backend->>Modal: POST /generate-token-endpoint (API Key + GeoJSON Feature)
        Modal->>Modal: Validate GeoJSON, Encrypt Target Fields, Store in /data/dudc_certificates.geojson & SQLite
        Modal-->>Backend: 210-bit Encrypted Security Token
    end
    Backend->>Modal: POST /confirm-issuance-endpoint (API Key + Token + GeoJSON Feature)
    Modal->>Modal: Mark is_confirmed=1 in GeoJSON DB & SQLite Audit Ledger
    Modal-->>Backend: {success: true, confirmed_at: ISO8601}
    Backend-->>Frontend: {success: true, token: "DUDC-..."}
    Frontend->>User: Display Official Green Verified Seal
```

---

## 🔑 Key Protocol Specifications

1. **Zero Client Cryptographic Secrets:**
   - No Feistel ciphers, decryption keys, or hashing salts reside on the local workstation or within the application source code.
   - All cryptographic token synthesis is performed exclusively inside the secure Modal environment.
2. **Endpoints & GeoJSON Database:**
   - **Generation:** `https://killd00zer--dudc-security-service-generate-token-endpoint.modal.run`
   - **Confirmation:** `https://killd00zer--dudc-security-service-confirm-issuance-endpoint.modal.run`
   - **GeoJSON Sync / Export (Admin):** `https://killd00zer--dudc-security-service-export-geojson-endpoint.us-east.modal.run`
   - **Admin DB Maintenance:** `https://killd00zer--dudc-security-service-admin-db-endpoint.us-east.modal.run` (`stats`, `delete_record`, `clear_all` with auto-backup)
   - **Office Key:** `DUDC_DAKAHLIA_OFFICE_SECRET_2026_KEY`
   - **GeoJSON Payload Policy:** `build_certificate_geojson_feature()` sends RFC 7946 `Feature` (`Polygon` / `Point` + all certificate properties, boundaries, segments, vertices) without heavy `croquis_base64` / `satellite_base64` blobs. `certi_encoder` stores records in `/data/dudc_certificates.geojson` alongside `/data/dudc_audit.db`.
3. **Audit Ledger & Issuance Lock:**
   - A certificate cannot be exported or printed as an official document without being confirmed in the central ledger.
   - Local offline generation is strictly blocked. If the internet connection is broken, the user is alerted to re-establish connectivity.
4. **Trial / Preview Token:**
   - During drafting, previewing, and design in Stage 2, the system utilizes a dedicated trial token:
     `DUDC-TRIAL-SAMPLE-PREVIEW-000000-000000`
   - This allows surveyors to adjust spacing and test layout without polluting the official central issuance audit log.

