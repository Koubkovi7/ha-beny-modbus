"""Editable daily charging windows, saved with the integration."""
from homeassistant.components.text import TextEntity
from homeassistant.const import EntityCategory

from .entity import BenyEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BenyChargingWindows(entry.runtime_data)])


class BenyChargingWindows(BenyEntity, TextEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:clock-outline"
    _attr_native_max = 255
    _attr_native_min = 0

    def __init__(self, coordinator):
        super().__init__(coordinator, "charging_windows")

    @property
    def native_value(self):
        return self.coordinator.entry.options.get(
            "charging_windows", self.coordinator.entry.data.get("charging_windows", "")
        )

    async def async_set_value(self, value):
        await self.coordinator.set_schedule(windows_text=value)
