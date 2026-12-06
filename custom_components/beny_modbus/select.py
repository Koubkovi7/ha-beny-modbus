"""Charging mode exposed as a standard device control."""
from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory

from .entity import BenyEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BenyChargingMode(entry.runtime_data)])


class BenyChargingMode(BenyEntity, SelectEntity):
    _attr_options = ["manual", "schedule"]
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator):
        super().__init__(coordinator, "charging_mode")

    @property
    def current_option(self):
        return self.coordinator.mode

    async def async_select_option(self, option):
        await self.coordinator.set_schedule(mode=option)
