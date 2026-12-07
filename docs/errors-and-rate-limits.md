# HTTP Status Codes & Rate Limits

## HTTP Status Codes

| Status Code | Meaning | `py-renogy` Handling |
| --- | --- | --- |
| `200 OK` | Request succeeded. | Returns parsed JSON body. |
| `401 Unauthorized` | `Access-Key`, `Timestamp`, or `Signature` is missing or invalid. | Raises `NotAuthorized`. |
| `404 Not Found` | Endpoint or resource not found. | Raises `UrlNotFound`. |
| `429 Too Many Requests` | Rate limit exceeded. | Raises `RateLimit`. |
| Other non-`200` | Server or unexpected error. | Logs error and returns `{"error": ...}`. |

## Rate Limits

- **Limit:** **30 requests per minute** per developer key.
- Exceeding this limit returns HTTP `429`.
- **Recommendation:** Keep polling intervals conservative (especially when iterating over multiple devices, since each device with telemetry triggers both `/device/data/latest/{deviceId}` and `/device/datamap/{deviceId}`), or contact the Renogy DC Home development team if higher throughput is required.
