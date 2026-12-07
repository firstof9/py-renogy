# Renogy Cloud API (OpenAPI) Documentation

Reference documentation for the **Renogy Developer Platform OpenAPI** (v0.9), sourced from Renogy's official developer documentation and verified against `py-renogy`.

## Overview

- **Base URL:** `https://openapi.renogy.com`
- **Protocol:** REST over HTTPS, accepting and returning JSON
- **Developer Portal:** [https://platform.renogy.com/](https://platform.renogy.com/)
- **Rate Limit:** 30 requests per minute per developer key

## Prerequisites

1. **Renogy Gateway:** A compatible Renogy gateway product (such as **Renogy ONE M1** or **Renogy ONE Core**) is required to bridge connected devices to the Renogy cloud.
2. **DC Home Ecosystem:** Devices must be paired to your account's gateway in the DC Home app.
3. **Developer Keys:**
   - Sign in to the [Renogy Developer Platform](https://platform.renogy.com/).
   - Open **API Key Management** in your account settings and generate an **Access-Key** (`AK`) and **Secret-Key** (`SK`).
   - Store the **Secret-Key** securely immediately upon creation—it cannot be viewed again.

## Documentation Index

- [Authentication & Request Signing](authentication.md)
- [API Endpoints](endpoints.md)
- [HTTP Status Codes & Rate Limits](errors-and-rate-limits.md)
