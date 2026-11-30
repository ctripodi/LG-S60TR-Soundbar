"""Discover and pair the selected soundbar using BlueZ."""

from __future__ import annotations

import asyncio
import logging
from uuid import uuid4

from bluetooth_classic import (
    SERIAL_PORT,
    BluetoothClassic,
    BluetoothClassicError,
    ClassicDevice,
    DeviceNotFoundError,
    PairingError,
)
from bluetooth_classic.agent import PairingAgent
from dbus_fast import BusType, DBusError, Variant
from dbus_fast.aio import MessageBus

from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
_SCAN_TIMEOUT = 8
_PAIR_TIMEOUT = 45
_SETUP_LOCK = f"{DOMAIN}_bluetooth_setup_lock"


def bluez_lock(hass: HomeAssistant) -> asyncio.Lock:
    """Serialize Classic discovery and pairing for this integration."""
    return hass.data.setdefault(_SETUP_LOCK, asyncio.Lock())


async def async_soundbar_visible(address: str) -> bool | None:
    """Check whether the soundbar answers without opening its control channel."""
    try:
        async with BluetoothClassic() as bluetooth:
            return await bluetooth.find_device_by_address(address, timeout=5) is not None
    except (BluetoothClassicError, DBusError, OSError, TimeoutError):
        _LOGGER.debug("Could not check soundbar presence with BlueZ", exc_info=True)
        return None


async def async_find_soundbars() -> list[ClassicDevice]:
    """List nearby LG devices and known, paired LG serial devices."""
    async with BluetoothClassic() as bluetooth:
        try:
            nearby = await bluetooth.discover(timeout=_SCAN_TIMEOUT)
        except BluetoothClassicError:
            _LOGGER.debug("Classic discovery failed; checking known devices", exc_info=True)
            nearby = []
        devices = {device.address: device for device in nearby}
        devices.update(
            (device.address, device)
            for device in await bluetooth.devices()
            if device.paired and device.offers(str(SERIAL_PORT))
        )
    return sorted(
        (
            device for device in devices.values()
            if (device.name or "").upper().startswith(("LG ", "LG-"))
            and (not device.paired or device.offers(str(SERIAL_PORT)))
        ),
        key=lambda device: (not device.paired, (device.name or "").casefold(), device.address),
    )


async def async_pair_and_trust(address: str) -> None:
    """Establish a persistent bond and trust only the selected device."""
    try:
        bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    except (DBusError, OSError, ValueError) as err:
        raise BluetoothClassicError("Unable to open the BlueZ system bus") from err

    try:
        async with BluetoothClassic(bus=bus) as bluetooth:
            device = await bluetooth.device(address)
            if device is None or not device.paired:
                nearby = await bluetooth.find_device_by_address(address, timeout=_SCAN_TIMEOUT)
                if nearby is None:
                    raise DeviceNotFoundError("The selected soundbar did not answer a Classic scan")
                device = await bluetooth.device(address) or nearby
            if not device.paired:
                await _async_pair_classic(bus, device)
                device = await bluetooth.device(address)
                if device is None or not device.paired:
                    raise PairingError("The selected soundbar did not retain its pairing")
            if not device.trusted:
                await bluetooth.trust(address)
    finally:
        bus.disconnect()


async def _async_pair_classic(bus: MessageBus, device: ClassicDevice) -> None:
    """Use the Classic transport and the agent capability verified on S60TR."""
    device_proxy = bus.get_proxy_object(
        "org.bluez", device.path, await bus.introspect("org.bluez", device.path)
    )
    properties = device_proxy.get_interface("org.freedesktop.DBus.Properties")
    remote = device_proxy.get_interface("org.bluez.Device1")
    manager_path = "/org/bluez"
    manager_proxy = bus.get_proxy_object(
        "org.bluez", manager_path, await bus.introspect("org.bluez", manager_path)
    )
    manager = manager_proxy.get_interface("org.bluez.AgentManager1")
    try:
        await properties.call_set("org.bluez.Device1", "PreferredBearer", Variant("s", "bredr"))
    except DBusError as err:
        if err.type not in (
            "org.freedesktop.DBus.Error.UnknownProperty",
            "org.freedesktop.DBus.Error.InvalidArgs",
            "org.bluez.Error.NotSupported",
        ):
            raise
        _LOGGER.debug("BlueZ does not expose the preferred Bluetooth transport")

    path = f"/org/homeassistant/lg_us60tr/agent_{uuid4().hex}"
    bus.export(path, PairingAgent(device.path))
    try:
        await manager.call_register_agent(path, "KeyboardDisplay")
        try:
            await asyncio.wait_for(remote.call_pair(), timeout=_PAIR_TIMEOUT)
            try:
                bonded = await properties.call_get("org.bluez.Device1", "Bonded")
            except DBusError as err:
                if err.type not in (
                    "org.freedesktop.DBus.Error.UnknownProperty",
                    "org.freedesktop.DBus.Error.InvalidArgs",
                ):
                    raise
            else:
                if not bonded.value:
                    raise PairingError("BlueZ did not save a bond for the selected soundbar")
        except (TimeoutError, asyncio.CancelledError):
            try:
                await asyncio.wait_for(remote.call_cancel_pairing(), timeout=3)
            except (DBusError, TimeoutError):
                _LOGGER.debug("BlueZ could not cancel pairing", exc_info=True)
            raise
        finally:
            try:
                await asyncio.wait_for(manager.call_unregister_agent(path), timeout=3)
            except (DBusError, TimeoutError):
                _LOGGER.debug("BlueZ could not unregister the pairing agent", exc_info=True)
    finally:
        bus.unexport(path)
