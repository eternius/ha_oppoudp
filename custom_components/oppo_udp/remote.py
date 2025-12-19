"""Remote control support for Oppo UDP-20x players."""

import asyncio
import logging
from typing import Any, Iterable

from homeassistant.components.remote import (
    ATTR_DELAY_SECS,
    ATTR_NUM_REPEATS,
    DEFAULT_DELAY_SECS,
    RemoteEntity,
)
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from oppoudpsdk import EVENT_DEVICE_STATE_UPDATED
from oppoudpsdk import PowerStatus, OppoRemoteCode, OppoClient, OppoDevice

from .entity import OppoUdpEntity
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0

async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Load Oppo UDP remote based on a config entry."""
    host = config_entry.data[CONF_HOST]
    manager = hass.data[DOMAIN][config_entry.entry_id]
    async_add_entities([OppoUdpRemote(host, DOMAIN, config_entry.entry_id, manager)])

class OppoUdpRemote(OppoUdpEntity, RemoteEntity):
    """Device that sends commands to an Oppo UDP."""

    @callback
    def async_client_created(self, client: OppoClient):
        """Handle when a new client is created (due to reconnections)."""
        client.add_event_handler(EVENT_DEVICE_STATE_UPDATED, self._on_device_state_updated)

    async def _on_device_state_updated(self, device: OppoDevice):
        """Handle a device state update event"""        
        self.schedule_update_ha_state()    

    @property
    def is_on(self) -> bool:
        """Return true if device is on."""
        if self.device:
            return self.device.power_status == PowerStatus.ON
        return False

    @property
    def should_poll(self):
        """No polling needed for Oppo UDP."""
        return False

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the device on."""
        if not self.device:
            _LOGGER.warning("Cannot turn on: device not connected to %s", self._host)
            return

        try:
            await self.device.async_send_command(OppoRemoteCode.PON)
        except Exception as err:
            _LOGGER.error(f"Failed to turn on device: {err}")
            raise

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the device off."""
        if not self.device:
            _LOGGER.warning("Cannot turn off: device not connected to %s", self._host)
            return

        try:
            await self.device.async_send_command(OppoRemoteCode.POF)
        except Exception as err:
            _LOGGER.error(f"Failed to turn off device: {err}")
            raise

    async def async_send_command(self, command: Iterable[str], **kwargs: Any) -> None:
        """Send a command to one device."""
        if not self.device:
            _LOGGER.warning("Cannot send commands: device not connected to %s", self._host)
            return

        num_repeats = kwargs.get(ATTR_NUM_REPEATS, 1)
        delay = kwargs.get(ATTR_DELAY_SECS, DEFAULT_DELAY_SECS)

        try:
            for _ in range(num_repeats):
                for single_command in command:
                    await self.device.async_send_command(single_command)
                    if delay > 0:
                        await asyncio.sleep(delay)
        except Exception as err:
            _LOGGER.error(f"Failed to send command: {err}")
            raise
