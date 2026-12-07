# API Endpoints

All endpoints are relative to the base URL `https://openapi.renogy.com` and require [authentication headers](authentication.md).

---

## 1. List Devices

Retrieves all top-level gateways/hubs and nested sub-devices associated with the account.

- **Method:** `GET`
- **Path:** `/device/list`
- **Response:** JSON `Array[Object]`

### Response Fields

| Field | Type | Description |
| --- | --- | --- |
| `deviceId` | `string` | Unique device identifier. |
| `sn` | `string` | Device serial number. |
| `sku` | `string` | Product SKU / model identifier. |
| `name` | `string` | User-assigned or default device name. |
| `category` | `string` | Device category. |
| `mac` | `string` | Physical communication / MAC address. |
| `firmware` | `string` | Installed firmware version. |
| `onlineStatus` | `string` | Connection status (`online` or `offline`). |
| `connectType` | `string` | Communication medium (see table below). |
| `addTime` | `int` | Timestamp when the device was added. |
| `sublist` | `Array[Object]` | Nested child sub-devices paired to the gateway (same schema without nested `sublist`). |

### Connection Types (`connectType`)

| Value | Meaning |
| --- | --- |
| `zigbee` | Zigbee |
| `bt` | Bluetooth |
| `rvc` | RVC |
| `rs485` | RS485 |
| `rs232` | RS232 |
| `ethernet` | Ethernet |
| `wifi` | Wi-Fi |
| `can` | CANBUS |
| `mesh` | Mesh |
| `""` | Hub (top-level gateway) or Unknown (sub-device) |

---

## 2. Device Datamap

Retrieves the telemetry schema (data dictionary) for a specific device, describing each metric's name, data type, unit, and read/write permissions.

- **Method:** `GET`
- **Path:** `/device/datamap/{deviceId}`
- **Response:** JSON `Array[Object]`

### Response Fields

| Field | Type | Description |
| --- | --- | --- |
| `name` | `string` | Metric key name (matches keys in `/device/data/latest/{deviceId}`, e.g., `batteryLevel`, `presentAmps`, `maximumCapacity`). |
| `type` | `string` | Data type (e.g., `float`, `int`). |
| `unit` | `string` | Measurement unit (e.g., `%`, `°C`, `V`, `A`, or `""` for unitless values). |
| `access` | `string` | Read/write operability (`RO` / `RW`). |

---

## 3. Latest Realtime Data

Retrieves the most recent telemetry readings for a specific device.

- **Method:** `GET`
- **Path:** `/device/data/latest/{deviceId}`
- **Response:** JSON `Object` containing a `data` dictionary mapping metric names to their latest values.

### Example Response

```json
{
  "data": {
    "batteryLevel": 54.784637,
    "heatingModeStatus": 0,
    "averageTemperature": -3
  }
}
```

> **Tip:** Pair keys in `data` with entries from `GET /device/datamap/{deviceId}` to attach measurement units (as `py-renogy` does by returning `(value, unit)` tuples).

---

## 4. Historical Data

Retrieves historical/aggregated metrics (such as solar yield history) for a specific device.

- **Method:** `GET`
- **Path:** `/device/data/history/{deviceId}`

### Query Parameters

| Parameter | Type | Description |
| --- | --- | --- |
| `year` | `int` | Target year (e.g., `2025`). |
| `month` | `int` | Target month (`1`–`12`). |
| `utcOffsetHours` | `int` | UTC timezone offset in hours. |

> **Note:** Remember to include URL-encoded query parameters in `param_str` when computing the request `Signature`.
