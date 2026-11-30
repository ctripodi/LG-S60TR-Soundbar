"""Configure a soundbar by discovery or by Bluetooth address."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, override

from bluetooth_classic import BluetoothClassicError, ClassicDevice, NoAdapterError
from dbus_fast import DBusError
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ADDRESS
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .bluetooth_setup import async_find_soundbars, async_pair_and_trust, bluez_lock
from .const import CONF_ON_DEMAND, DEFAULT_NAME, DOMAIN
from .coordinator import probe_soundbar

_LOGGER = logging.getLogger(__name__)


class LGUS60TRConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up one paired and reachable soundbar."""

    VERSION = 1

    def __init__(self) -> None:
        self._devices: list[ClassicDevice] = []
        self._scan: asyncio.Task[list[ClassicDevice]] | None = None
        self._setup: asyncio.Task[str | None] | None = None
        self._address: str | None = None
        self._error: str | None = None

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(step_id="user")
        return await self.async_step_scan()

    async def async_step_scan(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self._scan is None:
            self._scan = self.hass.async_create_task(self._async_discover())
        if not self._scan.done():
            return self.async_show_progress(
                step_id="scan", progress_action="scanning", progress_task=self._scan
            )
        self._devices = self._scan.result()
        self._scan = None
        return self.async_show_progress_done(next_step_id="choose")

    async def _async_discover(self) -> list[ClassicDevice]:
        async with bluez_lock(self.hass):
            try:
                return await async_find_soundbars()
            except (BluetoothClassicError, DBusError, OSError, TimeoutError):
                _LOGGER.debug("Could not scan for LG soundbars", exc_info=True)
                return []

    async def async_step_choose(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input and CONF_ADDRESS in user_input:
            try:
                self._address = _normalize_address(user_input[CONF_ADDRESS])
            except ValueError:
                errors[CONF_ADDRESS] = "invalid_address"
            else:
                await self.async_set_unique_id(_unique_id(self._address))
                self._abort_if_unique_id_configured()
                return await self.async_step_connect()

        configured = {entry.unique_id for entry in self._async_current_entries()}
        options = [
            SelectOptionDict(value=device.address, label=f"{device.name} ({device.address})")
            for device in self._devices
            if _unique_id(device.address) not in configured
        ]
        selector = TextSelector()
        if options:
            selector = SelectSelector(
                SelectSelectorConfig(
                    options=options, custom_value=True, mode=SelectSelectorMode.DROPDOWN
                )
            )
        return self.async_show_form(
            step_id="choose",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): selector}),
            errors=errors,
        )

    async def async_step_connect(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        assert self._address is not None
        if self._setup is None:
            self._setup = self.hass.async_create_task(self._async_setup_soundbar(self._address))
        if not self._setup.done():
            return self.async_show_progress(
                step_id="connect", progress_action="connecting", progress_task=self._setup
            )
        self._error = self._setup.result()
        self._setup = None
        return self.async_show_progress_done(next_step_id="finish")

    async def async_step_finish(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self._error is not None:
            return await self.async_step_retry()
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=DEFAULT_NAME,
            data={CONF_ADDRESS: self._address, CONF_ON_DEMAND: True},
        )

    async def async_step_retry(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return await self.async_step_connect()
        return self.async_show_form(step_id="retry", errors={"base": self._error})

    async def _async_setup_soundbar(self, address: str) -> str | None:
        async with bluez_lock(self.hass):
            try:
                await asyncio.wait_for(async_pair_and_trust(address), timeout=65)
            except NoAdapterError:
                _LOGGER.debug("No BlueZ adapter available during pairing", exc_info=True)
            except (BluetoothClassicError, DBusError, OSError, TimeoutError):
                _LOGGER.debug("Could not pair or trust the selected soundbar", exc_info=True)
                return "pairing_failed"
        try:
            await self.hass.async_add_executor_job(probe_soundbar, address)
        except (OSError, TimeoutError):
            _LOGGER.debug("Could not validate the soundbar RFCOMM session", exc_info=True)
            return "cannot_connect"
        except Exception:
            _LOGGER.exception("Unexpected error validating the soundbar connection")
            return "unknown"
        return None


def _unique_id(address: str) -> str:
    return address.replace(":", "").lower()


def _normalize_address(value: str) -> str:
    compact = value.strip().replace(":", "").replace("-", "")
    if re.fullmatch(r"[0-9A-Fa-f]{12}", compact) is None:
        raise ValueError("invalid Bluetooth address")
    return ":".join(compact[index : index + 2] for index in range(0, 12, 2)).upper()
