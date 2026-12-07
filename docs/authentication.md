# Authentication & Request Signing

Every request to the Renogy OpenAPI (`https://openapi.renogy.com`) must be authenticated using HTTP headers signed with your developer **Secret-Key**.

## Required HTTP Headers

| Header | Type | Description |
| --- | --- | --- |
| `Access-Key` | `string` | Your public developer Access-Key (`AK`) from the Renogy Developer Platform. |
| `Timestamp` | `string` | Current Unix timestamp in **milliseconds** (e.g., `1700000000000`). Used to prevent replay attacks. |
| `Signature` | `string` | Base64-encoded HMAC-SHA256 digest computed from the request metadata and your `Secret-Key`. |
| `Content-Type` | `string` | `application/json` (recommended for JSON payloads). |

## Signature Algorithm

1. Construct the string to sign by joining the timestamp, request path, and URL-encoded query string with `.`:

   ```text
   {timestamp}.{path}.{param_str}
   ```

   - `timestamp`: Current Unix timestamp in milliseconds.
   - `path`: Request path starting with `/` (e.g., `/device/list` or `/device/data/latest/1234567890`).
   - `param_str`: URL-encoded query parameters (empty string `""` when there are no query parameters).

2. Compute the **HMAC-SHA256** digest of the UTF-8 encoded string using your UTF-8 encoded `Secret-Key`.
3. Base64-encode the resulting digest and decode as UTF-8.

### Python Example

```python
import base64
import hashlib
import hmac
import time
from urllib.parse import urlencode


def calc_sign(path: str, param_str: str, ts: int, secret_key: str) -> str:
    """Calculate the Renogy OpenAPI HMAC-SHA256 signature."""
    str_to_sign = f"{ts}.{path}.{param_str}".encode()
    hmac_obj = hmac.new(secret_key.encode("utf-8"), str_to_sign, hashlib.sha256)
    return base64.b64encode(hmac_obj.digest()).decode("utf-8")


timestamp = int(time.time() * 1000)
path = "/device/list"
signature = calc_sign(path, urlencode({}), timestamp, "YOUR_SECRET_KEY")

headers = {
    "Access-Key": "YOUR_ACCESS_KEY",
    "Timestamp": str(timestamp),
    "Signature": signature,
    "Content-Type": "application/json",
}
```

## Security Notes

- Never expose your `Secret-Key` in client-side or browser code.
- Invalid or missing `Access-Key`, `Timestamp`, or `Signature` headers result in an HTTP `401` response.
