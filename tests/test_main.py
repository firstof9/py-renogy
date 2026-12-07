"""Library tests."""

import logging
from unittest.mock import MagicMock

import aiohttp
import pytest
from aiohttp.client_exceptions import ContentTypeError, ServerTimeoutError

import renogyapi
from renogyapi import BASE_URL, DEVICE_LIST
from renogyapi.exceptions import NoDevices, NotAuthorized, RateLimit, UrlNotFound
from tests.common import load_fixture

pytestmark = pytest.mark.asyncio


def _mock_empty_realtime(mock_aioclient, device_ids: list[str]) -> None:
    """Register empty realtime data responses for a list of device IDs."""
    for device_id in device_ids:
        mock_aioclient.get(
            f"{BASE_URL}/device/data/latest/{device_id}",
            status=200,
            body="",
            repeat=True,
        )


async def test_get_devices(mock_aioclient, renogy_client, caplog):
    """Test get_devices function."""
    mock_aioclient.get(
        BASE_URL + DEVICE_LIST,
        status=200,
        body=load_fixture("device_list.json"),
        repeat=True,
    )
    _mock_empty_realtime(
        mock_aioclient,
        [
            "1234567890",
            "12345678901",
            "12345678902",
            "12345678904",
            "12345678905",
            "12345678906",
            "12345678907",
            "12345678909",
        ],
    )
    for device_id in ("12345678903", "12345678908"):
        mock_aioclient.get(
            f"{BASE_URL}/device/data/latest/{device_id}",
            status=200,
            body=load_fixture("realtime_data.json"),
            repeat=True,
        )
        mock_aioclient.get(
            f"{BASE_URL}/device/datamap/{device_id}",
            status=200,
            body=load_fixture("datamap.json"),
            repeat=True,
        )

    data = await renogy_client.get_devices()
    assert data["12345678903"]["data"]["batteryLevel"] == (54.784637, "%")
    assert data["12345678903"]["data"]["heatingModeStatus"] == (0, "")
    assert data["12345678903"]["data"]["averageTemperature"] == (-3, "°C")
    assert data["12345678904"]["connection"] == "Unknown"
    assert data["12345678903"]["parent"] == "1234567890"
    assert data["12345678906"]["parent"] == "12345678905"


async def test_get_devices_exception(mock_aioclient, renogy_client, caplog):
    """Test get_devices raises NoDevices on empty response."""
    mock_aioclient.get(
        BASE_URL + DEVICE_LIST,
        status=200,
        body="[]",
        repeat=True,
    )
    with pytest.raises(NoDevices):
        await renogy_client.get_devices()


async def test_get_devices_no_sublist(mock_aioclient, renogy_client, caplog):
    """Test get_devices when a hub has no subdevices."""
    mock_aioclient.get(
        BASE_URL + DEVICE_LIST,
        status=200,
        body=load_fixture("device_list_error.json"),
        repeat=True,
    )
    _mock_empty_realtime(
        mock_aioclient,
        ["1234567890", "12345678901", "12345678902", "12345678903", "12345678904"],
    )
    with caplog.at_level(logging.DEBUG):
        await renogy_client.get_devices()
    assert "No subdevices found." in caplog.text


async def test_get_devices_with_session(mock_aioclient):
    """Test get_devices function with external session."""
    mock_aioclient.get(
        BASE_URL + DEVICE_LIST,
        status=200,
        body="[]",
    )
    async with aiohttp.ClientSession() as session:
        handler = renogyapi.Renogy(
            secret_key="fakeSecretKey", access_key="FakeAccessKey", session=session
        )
        with pytest.raises(NoDevices):
            await handler.get_devices()


@pytest.mark.parametrize(
    ("status", "expected_exc"),
    [
        (404, UrlNotFound),
        (401, NotAuthorized),
        (429, RateLimit),
    ],
)
async def test_process_request_error_status_raises(
    mock_aioclient, renogy_client, status, expected_exc
):
    """Test process_request raises expected exceptions for HTTP error statuses."""
    url = f"{BASE_URL}/{status}"
    mock_aioclient.get(url, status=status)
    with pytest.raises(expected_exc):
        await renogy_client.process_request(url, {})


@pytest.mark.parametrize(
    ("path", "body", "expected"),
    [
        ("/500", "Error", {"error": "Error"}),
        ("/500json", '{"msg": "failure"}', {"error": {"msg": "failure"}}),
    ],
)
async def test_process_request_server_errors(
    mock_aioclient, renogy_client, path, body, expected
):
    """Test process_request returns error envelope for 500 responses."""
    url = BASE_URL + path
    mock_aioclient.get(url, status=500, body=body)
    resp = await renogy_client.process_request(url, {})
    assert resp == expected


async def test_process_request_exceptions(mock_aioclient, renogy_client):
    """Test process_request exceptions."""
    # Timeout
    mock_aioclient.get(BASE_URL + "/timeout", exception=ServerTimeoutError())
    resp = await renogy_client.process_request(BASE_URL + "/timeout", {})
    assert resp == {"error": renogyapi.ERROR_TIMEOUT}

    # Non-JSON response
    mock_aioclient.get(BASE_URL + "/nonjson", status=200, body="Not JSON")
    resp = await renogy_client.process_request(BASE_URL + "/nonjson", {})
    assert resp == {"error": "Not JSON"}


async def test_process_request_unicode_error(mock_aioclient, renogy_client):
    """Test process_request UnicodeDecodeError handling."""
    # body=b"\xff" triggers UnicodeDecodeError on text()
    mock_aioclient.get(BASE_URL + "/unicode", status=200, body=b"\xff")
    resp = await renogy_client.process_request(BASE_URL + "/unicode", {})
    assert "error" in resp
    assert resp["error"] == "\ufffd"


async def test_process_request_content_type_error(mock_aioclient, renogy_client):
    """Test process_request ContentTypeError handling."""
    mock_aioclient.get(
        BASE_URL + "/contenttype", exception=ContentTypeError(MagicMock(), ())
    )
    resp = await renogy_client.process_request(BASE_URL + "/contenttype", {})
    assert "error" in resp
    assert isinstance(resp["error"], str)
    assert "ContentTypeError" in resp["error"]


async def test_datamap_caching(mock_aioclient, renogy_client):
    """Test datamap is fetched once and cached for subsequent polls."""
    device_id = "12345678903"
    mock_aioclient.get(
        f"{BASE_URL}/device/data/latest/{device_id}",
        status=200,
        body=load_fixture("realtime_data.json"),
        repeat=True,
    )
    # Register datamap with repeat=False so a second call would fail
    mock_aioclient.get(
        f"{BASE_URL}/device/datamap/{device_id}",
        status=200,
        body=load_fixture("datamap.json"),
        repeat=False,
    )

    first = await renogy_client.get_realtime_data(device_id)
    second = await renogy_client.get_realtime_data(device_id)
    assert first["batteryLevel"] == (54.784637, "%")
    assert second["batteryLevel"] == (54.784637, "%")


async def test_get_history_data(mock_aioclient, renogy_client):
    """Test get_history_data appends query params and sends default headers."""
    device_id = "12345678903"
    expected_url = (
        f"{BASE_URL}/device/data/history/{device_id}"
        "?year=2025&month=6&utcOffsetHours=-7"
    )
    mock_aioclient.get(
        expected_url,
        status=200,
        body='{"yield": 42.5}',
    )

    resp = await renogy_client.get_history_data(
        device_id, year=2025, month=6, utc_offset_hours=-7
    )
    assert resp == {"yield": 42.5}


async def test_get_devices_error_envelope(mock_aioclient, renogy_client):
    """Test get_devices handles non-list error responses gracefully."""
    mock_aioclient.get(BASE_URL + DEVICE_LIST, status=500, body="Server Error")
    data = await renogy_client.get_devices()
    assert data == {}


async def test_get_realtime_data_datamap_error(mock_aioclient, renogy_client):
    """Test get_realtime_data handles non-list datamap error responses gracefully."""
    device_id = "12345678903"
    mock_aioclient.get(
        f"{BASE_URL}/device/data/latest/{device_id}",
        status=200,
        body=load_fixture("realtime_data.json"),
    )
    mock_aioclient.get(
        f"{BASE_URL}/device/datamap/{device_id}",
        status=500,
        body="Server Error",
    )
    data = await renogy_client.get_realtime_data(device_id)
    assert data["batteryLevel"] == 54.784637


async def test_context_manager(mock_aioclient):
    """Test Renogy async context manager manages its own session."""
    mock_aioclient.get(BASE_URL + DEVICE_LIST, status=200, body="[]")
    async with renogyapi.Renogy(
        secret_key="fakeSecretKey", access_key="FakeAccessKey"
    ) as client:
        assert client._session is not None
        with pytest.raises(NoDevices):
            await client.get_devices()
    assert client._session is None
