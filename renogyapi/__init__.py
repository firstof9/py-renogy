"""Main library functions for py_renogy."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any
from urllib.parse import urlencode

import aiohttp  # type: ignore
from aiohttp.client_exceptions import ContentTypeError, ServerTimeoutError

from .auth import calc_sign
from .exceptions import NoDevices, NotAuthorized, RateLimit, UrlNotFound

CONNECTION_TYPE = {
    "zigbee": "Zigbee",
    "bt": "Bluetooth",
    "rvc": "RVC",
    "rs485": "RS485",
    "rs232": "RS232",
    "ethernet": "Ethernet",
    "wifi": "Wifi",
    "can": "CANBUS",
    "mesh": "Mesh",
    "": "Hub",
}

SUBDEVICE_CONNECTION_TYPE = {**CONNECTION_TYPE, "": "Unknown"}

STATUS_EXCEPTIONS: dict[int, type[Exception]] = {
    404: UrlNotFound,
    401: NotAuthorized,
    429: RateLimit,
}

BASE_URL = "https://openapi.renogy.com"
DEVICE_LIST = "/device/list"

_LOGGER = logging.getLogger(__name__)
DEFAULT_HEADERS = {
    "Content-Type": "application/json",
}
ERROR_TIMEOUT = "Timeout while updating"


class Renogy:
    """Represent a Renogy Hub."""

    def __init__(
        self,
        secret_key: str,
        access_key: str,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        """Initialize."""
        self._key = secret_key
        self._access_key = access_key
        self._session = session
        self._owns_session = False
        self._device_list: dict[Any, Any] = {}
        self._datamaps: dict[str, list[dict[str, Any]]] = {}

    async def __aenter__(self) -> Renogy:
        """Enter async context manager, creating a shared session if needed."""
        if self._session is None:
            self._session = aiohttp.ClientSession()
            self._owns_session = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any | None,
    ) -> None:
        """Exit async context manager, closing owned session."""
        if self._owns_session and self._session is not None:
            await self._session.close()
            self._session = None
            self._owns_session = False

    async def process_request(
        self,
        url: str,
        headers: dict,
    ) -> Any:
        """Process API requests."""
        if self._session is not None:
            return await self._request(self._session, url, headers)

        async with aiohttp.ClientSession() as session:
            return await self._request(session, url, headers)

    async def _request(
        self,
        session: aiohttp.ClientSession,
        url: str,
        headers: dict,
    ) -> Any:
        """Process API requests."""
        _LOGGER.debug("Request URL: %s", url)
        timeout = aiohttp.ClientTimeout(total=90)
        try:
            async with session.get(url, headers=headers, timeout=timeout) as response:
                if exc_cls := STATUS_EXCEPTIONS.get(response.status):
                    raise exc_cls

                message: Any = {}
                try:
                    message = await response.text()
                except UnicodeDecodeError:
                    _LOGGER.debug("Decoding error.")
                    data = await response.read()
                    message = data.decode(errors="replace")

                try:
                    message = json.loads(message)
                except ValueError:
                    _LOGGER.warning("Non-JSON response: %s", message)
                    message = {"error": message}

                if response.status != 200:
                    _LOGGER.error(  # pylint: disable-next=line-too-long
                        "An error retrieving data from the server, code: %s\n"
                        "message: %s",
                        response.status,
                        message,
                    )
                    if not isinstance(message, dict) or "error" not in message:
                        message = {"error": message}
                return message
        except (TimeoutError, ServerTimeoutError):
            _LOGGER.error("%s: %s", ERROR_TIMEOUT, url)
            message = {"error": ERROR_TIMEOUT}
        except ContentTypeError as err:
            _LOGGER.error("%s", err)
            message = {"error": f"{err.__class__.__name__}: {err}"}

        return message

    async def _signed_get(
        self,
        path: str,
        params: dict[Any, Any] | None = None,
    ) -> Any:
        """Build signed headers and perform a GET request."""
        timestamp = int(time.time() * 1000)
        param_str = urlencode(params or {})
        signature = calc_sign(path, param_str, timestamp, self._key)
        headers = {
            **DEFAULT_HEADERS,
            "Access-Key": self._access_key,
            "Signature": signature,
            "Timestamp": str(timestamp),
        }
        url = f"{BASE_URL}{path}?{param_str}" if param_str else f"{BASE_URL}{path}"
        return await self.process_request(url, headers)

    async def _build_device(
        self,
        raw: dict[str, Any],
        *,
        parent_id: str | None = None,
    ) -> dict[str, Any]:
        """Build a normalized device dictionary with realtime data."""
        connection_map = (
            SUBDEVICE_CONNECTION_TYPE if parent_id is not None else CONNECTION_TYPE
        )
        data: dict[str, Any] = {}
        if parent_id is not None:
            data["parent"] = parent_id
        data["deviceId"] = raw["deviceId"]
        data["name"] = raw["name"]
        data["mac"] = raw["mac"]
        data["firmware"] = raw["firmware"]
        data["status"] = raw["onlineStatus"]
        data["connection"] = connection_map.get(raw["connectType"], "Unknown")
        data["serial"] = raw["sn"]
        data["model"] = raw["sku"]
        if "category" in raw:
            data["category"] = raw["category"]
        if "addTime" in raw:
            data["addTime"] = raw["addTime"]
        data["data"] = await self.get_realtime_data(data["deviceId"])
        return data

    async def get_devices(self) -> dict:
        """Provide list of devices associated with account."""
        if self._session is None:
            async with self:
                return await self._get_devices()
        return await self._get_devices()

    async def _get_devices(self) -> dict:
        """Fetch and build all devices using the active session."""
        responses = await self._signed_get(DEVICE_LIST)

        _LOGGER.debug("Response: %s", responses)

        if not isinstance(responses, list):
            _LOGGER.error("Unexpected device list response: %s", responses)
            return {}

        if len(responses) == 0:
            _LOGGER.info("Renogy API returned no devices.")
            raise NoDevices

        pending: list[tuple[dict[str, Any], str | None]] = []
        for response in responses:
            if "deviceId" in response.keys():
                pending.append((response, None))

                if "sublist" in response.keys():
                    subdevices = response["sublist"]
                    try:
                        length = len(subdevices[0])
                    except (TypeError, IndexError):
                        length = 0
                        _LOGGER.warning("No subdevices found.")
                    if length > 0:
                        for device in subdevices:
                            _LOGGER.debug("Device: %s", device)
                            pending.append((device, response["deviceId"]))

        built_devices = await asyncio.gather(
            *(self._build_device(raw, parent_id=pid) for raw, pid in pending)
        )
        processed_devices = {device["deviceId"]: device for device in built_devices}

        self._device_list = processed_devices
        return self._device_list

    async def get_realtime_data(self, device_id: str) -> dict:
        """Provide realtime data of specified device_id."""
        response = await self._signed_get(f"/device/data/latest/{device_id}")
        _LOGGER.debug("Response realtime: %s", response)
        if not isinstance(response, dict) or "data" not in response:
            _LOGGER.warning("No data in API response.")
            return {}

        if response["data"] != {}:
            datamap = self._datamaps.get(device_id)
            if datamap is None:
                fetched = await self._signed_get(f"/device/datamap/{device_id}")
                _LOGGER.debug("Datamap: %s", fetched)
                if isinstance(fetched, list):
                    datamap = fetched
                    self._datamaps[device_id] = datamap
                else:
                    _LOGGER.warning("Unexpected datamap response: %s", fetched)
                    datamap = []
            for reading in datamap:
                key = reading["name"]
                if key in response["data"]:
                    response["data"][key] = (
                        response["data"][key],
                        reading["unit"],
                    )

        return response["data"]

    async def get_history_data(
        self,
        device_id: str,
        year: int,
        month: int,
        utc_offset_hours: int = 0,
    ) -> Any:
        """Provide historical data of specified device_id."""
        params = {
            "year": year,
            "month": month,
            "utcOffsetHours": utc_offset_hours,
        }
        response = await self._signed_get(f"/device/data/history/{device_id}", params)
        _LOGGER.debug("Response history: %s", response)
        return response
