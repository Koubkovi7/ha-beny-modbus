"""Constants for BENY Modbus."""
from homeassistant.const import Platform

DOMAIN = "beny_modbus"
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.NUMBER, Platform.SWITCH, Platform.SELECT, Platform.TEXT]
CONF_UNIT = "unit_id"
CONF_TRANSPORT = "transport"
CONF_MAX_CURRENT = "max_current"
CONF_CONTROL = "control_enabled"
CONF_MODE = "charging_mode"
CONF_WINDOWS = "charging_windows"
DEFAULT_MAX_CURRENT = 6
DEFAULT_PORT = 502
VERSION = "0.1.8"
POLL_SECONDS = 2
