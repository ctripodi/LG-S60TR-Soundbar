from __future__ import annotations

import asyncio
from dataclasses import replace
import logging
import threading
from functools import partial
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .bluetooth_setup import async_soundbar_visible, bluez_lock
from .const import (
    COMMAND_TIMEOUT,
    CONF_ON_DEMAND,
    CONNECT_TIMEOUT,
    DEFAULT_CHANNELS,
    DOMAIN,
    PRESENCE_INTERVAL,
    UPDATE_INTERVAL,
)
from .core import InputSource, SoundbarClient, SoundbarState, SoundMode
from .core.linux import LinuxRFCOMMTransport

_LOGGER = logging.getLogger(__name__)


class LGUS60TRCoordinator(DataUpdateCoordinator[SoundbarState]):
    """Own the soundbar connection and serialize its blocking SPP operations."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=(
                PRESENCE_INTERVAL if entry.data.get(CONF_ON_DEMAND) else UPDATE_INTERVAL
            ),
            always_update=False,
        )
        self.address: str = entry.data[CONF_ADDRESS]
        self._io_lock = threading.Lock()
        self._operation_lock = asyncio.Lock()
        self._shutting_down = False
        self._auto_reconnect = not entry.data.get(CONF_ON_DEMAND, False)
        self._startup_connect_pending = not self._auto_reconnect
        self._client = SoundbarClient(
            LinuxRFCOMMTransport(self.address, DEFAULT_CHANNELS),
            listener=self._state_received,
        )
        _LOGGER.debug(
            "Created coordinator for %s with RFCOMM channels %s",
            self.address,
            DEFAULT_CHANNELS,
        )

    @property
    def channel(self) -> int | None:
        """Return the active RFCOMM channel."""
        return self._client.channel

    async def _async_update_data(self) -> SoundbarState:
        _LOGGER.debug("Refreshing soundbar state")
        try:
            async with self._operation_lock:
                state = await self.hass.async_add_executor_job(self._refresh)
                self.update_interval = UPDATE_INTERVAL if state.connected else PRESENCE_INTERVAL
                if state.connected:
                    return state
                async with bluez_lock(self.hass):
                    visible = await async_soundbar_visible(self.address)
                if self._startup_connect_pending and visible is not None:
                    self._startup_connect_pending = False
                    if visible:
                        try:
                            state = await self.hass.async_add_executor_job(
                                self._run_command, None
                            )
                        except (OSError, TimeoutError):
                            _LOGGER.warning(
                                "Could not connect to the soundbar at startup", exc_info=True
                            )
                        else:
                            self.update_interval = UPDATE_INTERVAL
                            return state
                return replace(state, visible=visible)
        except (OSError, TimeoutError) as error:
            _LOGGER.warning("Soundbar refresh failed: %s", error, exc_info=True)
            raise UpdateFailed(
                f"Unable to communicate with {self.address}: {error}"
            ) from error

    def _refresh(self) -> SoundbarState:
        with self._io_lock:
            try:
                if self._client.state.connected:
                    _LOGGER.debug("Querying state on the existing RFCOMM connection")
                    return self._client.query_state(timeout=COMMAND_TIMEOUT)
                if not self._auto_reconnect:
                    return self._client.state
                return self._client.connect(timeout=CONNECT_TIMEOUT, keep_input=True)
            except (OSError, TimeoutError):
                _LOGGER.debug("Closing failed RFCOMM session", exc_info=True)
                self._client.close()
                raise

    async def async_connect(self) -> None:
        """Open the control session on request."""
        await self._async_command(None)

    async def async_disconnect(self) -> None:
        """Release the session and leave reconnection to the user."""
        async with self._operation_lock:
            self._startup_connect_pending = False
            state = await self.hass.async_add_executor_job(self._disconnect)
            self.update_interval = PRESENCE_INTERVAL
            self.async_set_updated_data(replace(state, visible=True))

    def _disconnect(self) -> SoundbarState:
        with self._io_lock:
            self._auto_reconnect = False
            self._client.close()
            return self._client.state

    async def async_set_volume(self, volume: int) -> None:
        await self._async_command("set_volume", volume)

    async def async_set_muted(self, muted: bool) -> None:
        await self._async_command("set_muted", muted)

    async def async_set_input_source(self, source: InputSource | str) -> None:
        await self._async_command("set_input_source", source)

    async def async_set_sound_mode(self, mode: SoundMode | str) -> None:
        await self._async_command("set_sound_mode", mode)

    async def async_set_woofer_level(self, level: int) -> None:
        await self._async_command("set_woofer_level", level)

    async def async_set_center_level(self, level: int) -> None:
        await self._async_command("set_center_level", level)

    async def async_set_rear_level(self, level: int) -> None:
        await self._async_command("set_rear_level", level)

    async def async_set_night_mode(self, enabled: bool) -> None:
        await self._async_command("set_night_mode", enabled)

    async def _async_command(self, method: str | None, *args: Any) -> None:
        _LOGGER.debug("Running soundbar command %s with arguments %r", method, args)
        try:
            async with self._operation_lock:
                state = await self.hass.async_add_executor_job(
                    partial(self._run_command, method, *args)
                )
                self._startup_connect_pending = False
                self.update_interval = UPDATE_INTERVAL
                self.async_set_updated_data(state)
        except (OSError, TimeoutError) as error:
            _LOGGER.exception("Soundbar command %s failed", method)
            self.async_set_update_error(error)
            raise HomeAssistantError(
                f"Unable to send command to {self.address}: {error}"
            ) from error
        _LOGGER.info("Soundbar command %s completed", method or "connect")

    def _run_command(self, method: str | None, *args: Any) -> SoundbarState:
        with self._io_lock:
            try:
                if not self._client.state.connected:
                    self._client.connect(
                        timeout=CONNECT_TIMEOUT, keep_input=method != "set_input_source"
                    )
                if method is None:
                    return self._client.state
                command = getattr(self._client, method)
                return command(*args, timeout=COMMAND_TIMEOUT)
            except (OSError, TimeoutError):
                self._client.close()
                raise

    def _state_received(self, state: SoundbarState) -> None:
        _LOGGER.debug("Received pushed soundbar state: %s", state)
        if not self._shutting_down:
            self.hass.loop.call_soon_threadsafe(self._async_apply_state, state)

    @callback
    def _async_apply_state(self, state: SoundbarState) -> None:
        if not self._shutting_down:
            self.async_set_updated_data(state)

    async def async_shutdown(self) -> None:
        _LOGGER.info("Shutting down LG US60TR coordinator")
        self._shutting_down = True
        async with self._operation_lock:
            await self.hass.async_add_executor_job(self._close)

    def _close(self) -> None:
        with self._io_lock:
            self._client.close()


def probe_soundbar(address: str) -> SoundbarState:
    """Connect once during config flow validation and return the initial state."""
    _LOGGER.info("Probing soundbar %s over RFCOMM", address)
    client = SoundbarClient(LinuxRFCOMMTransport(address, DEFAULT_CHANNELS))
    try:
        state = client.connect(timeout=CONNECT_TIMEOUT, keep_input=True)
        _LOGGER.info("Soundbar %s RFCOMM probe succeeded", address)
        return state
    finally:
        client.close()
