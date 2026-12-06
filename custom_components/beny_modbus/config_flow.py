"""UI setup; discovery/validation never writes to the charger."""
import logging

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    DOMAIN, CONF_UNIT, CONF_TRANSPORT, CONF_MAX_CURRENT, CONF_CONTROL,
    CONF_MODE, CONF_WINDOWS,
    DEFAULT_MAX_CURRENT, DEFAULT_PORT,
)
from .library.protocol import BenyError, ModbusClient
from .library.device import BenyDevice, CommandRejected
from .schedule import parse_windows

_LOGGER = logging.getLogger(__name__)

def connection_schema(defaults=None):
    d = defaults or {}
    return vol.Schema({
        vol.Required(CONF_NAME, default=d.get(CONF_NAME, "BENY Wallbox")): str,
        vol.Required(CONF_HOST, default=d.get(CONF_HOST, "")): str,
        vol.Required(CONF_PORT, default=d.get(CONF_PORT, DEFAULT_PORT)):
            vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
        vol.Required(CONF_TRANSPORT, default=d.get(CONF_TRANSPORT, "tcp")):
            vol.In({"rtu_over_tcp": "Modbus RTU over TCP", "tcp": "Modbus TCP"}),
        vol.Required(CONF_UNIT, default=d.get(CONF_UNIT, 1)):
            selector.NumberSelector(selector.NumberSelectorConfig(
                min=1, max=247, step=1, mode=selector.NumberSelectorMode.BOX,
            )),
    })

def options_schema(defaults=None, include_schedule=True):
    d = defaults or {}
    fields = {
        vol.Required(CONF_MAX_CURRENT, default=d.get(CONF_MAX_CURRENT, DEFAULT_MAX_CURRENT)):
            vol.All(vol.Coerce(int), vol.Range(min=6, max=32)),
        vol.Required(CONF_CONTROL, default=d.get(CONF_CONTROL, True)): bool,
    }
    if include_schedule:
        fields[vol.Required(CONF_MODE, default=d.get(CONF_MODE, "manual"))] = (
            vol.In({"manual": "Manual", "schedule": "Schedule"})
        )
        fields[vol.Optional(CONF_WINDOWS, default=d.get(CONF_WINDOWS, ""))] = (
            selector.TextSelector(selector.TextSelectorConfig(multiline=True))
        )
    return vol.Schema(fields)

async def validate_connection(data):
    client = ModbusClient(
        data[CONF_HOST], data[CONF_PORT], data[CONF_UNIT], data[CONF_TRANSPORT]
    )
    try:
        device = BenyDevice(client)
        identity = await device.identify()
        await device.poll()
        return identity
    finally:
        await client.close()

class BenyConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return BenyOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        placeholders = {"error": ""}
        if user_input is not None:
            user_input[CONF_UNIT] = int(user_input[CONF_UNIT])
            user_input[CONF_HOST] = user_input[CONF_HOST].strip().lower().rstrip(".")
            unique = f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}:{user_input[CONF_UNIT]}"
            await self.async_set_unique_id(unique)
            self._abort_if_unique_id_configured()
            try:
                await validate_connection(user_input)
            except CommandRejected as err:
                errors["base"] = "unsupported_device"
                placeholders["error"] = str(err)
                _LOGGER.warning("BENY setup validation failed: %s", err)
            except (BenyError, ValueError) as err:
                errors["base"] = "cannot_connect"
                placeholders["error"] = str(err) or type(err).__name__
                _LOGGER.warning("BENY setup validation failed: %s", placeholders["error"])
            else:
                self._connection_data = user_input
                return await self.async_step_limits()
        return self.async_show_form(
            step_id="user", data_schema=connection_schema(user_input), errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_limits(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(
                title=self._connection_data[CONF_NAME],
                data={**self._connection_data, **user_input},
            )
        return self.async_show_form(step_id="limits", data_schema=options_schema(include_schedule=False))

    async def async_step_reconfigure(self, user_input=None):
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        errors = {}
        placeholders = {"error": ""}
        if user_input is not None:
            user_input[CONF_UNIT] = int(user_input[CONF_UNIT])
            user_input[CONF_HOST] = user_input[CONF_HOST].strip().lower().rstrip(".")
            unique = f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}:{user_input[CONF_UNIT]}"
            if any(e.entry_id != entry.entry_id and e.unique_id == unique
                   for e in self._async_current_entries()):
                errors["base"] = "already_configured"
            else:
                try:
                    await validate_connection(user_input)
                except CommandRejected as err:
                    errors["base"] = "unsupported_device"
                    placeholders["error"] = str(err)
                    _LOGGER.warning("BENY reconfiguration validation failed: %s", err)
                except (BenyError, ValueError) as err:
                    errors["base"] = "cannot_connect"
                    placeholders["error"] = str(err) or type(err).__name__
                    _LOGGER.warning("BENY reconfiguration validation failed: %s", placeholders["error"])
                else:
                    return self.async_update_reload_and_abort(
                        entry, data={**entry.data, **user_input},
                        title=user_input[CONF_NAME], unique_id=unique,
                    )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=connection_schema(user_input or entry.data), errors=errors,
            description_placeholders=placeholders,
        )

class BenyOptionsFlow(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            try:
                windows = parse_windows(user_input.get(CONF_WINDOWS, ""))
                if user_input[CONF_MODE] == "schedule" and not windows:
                    raise ValueError("A schedule needs at least one window")
                if user_input[CONF_MODE] == "schedule" and not user_input[CONF_CONTROL]:
                    raise ValueError("Enable controls before using the schedule")
            except ValueError:
                return self.async_show_form(
                    step_id="init", data_schema=options_schema(user_input),
                    errors={"base": "invalid_schedule"},
                )
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=options_schema({**self.config_entry.data, **self.config_entry.options}),
        )
