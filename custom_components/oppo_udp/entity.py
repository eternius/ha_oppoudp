"""Base Entity for the Oppo UDP-20x integration."""

import logging
from typing import Any, Dict, Optional

from homeassistant.core import callback
from homeassistant.helpers.entity import DeviceInfo, Entity
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from oppoudpsdk import OppoClient, OppoDevice

from .const import DOMAIN, SIGNAL_CLIENT_CREATED, SIGNAL_CONNECTED, SIGNAL_DISCONNECTED
from .manager import OppoUdpManager

_LOGGER = logging.getLogger(__name__)

class OppoUdpEntity(Entity):
    """Base class for Oppo Home Assistant entities."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, host: str, name: str, identifier: str, manager: OppoUdpManager) -> None:
        """Initialize the Oppo UDP entity."""
        super().__init__()
        self._host = host
        self._name = name
        self._identifier = identifier
        self._manager = manager

    @property
    def device(self) -> Optional[OppoDevice]:
        """Return the Oppo device."""
        return self._manager.device

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return self._manager.online

    @property
    def host(self) -> str:
        """Return the host name of the device."""
        return self._host

    @property
    def name(self) -> str:
        """Return the name of the entity."""
        return self._name

    @property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return self._identifier

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info dictionary."""
        info: DeviceInfo = {
            "identifiers": {(DOMAIN, self._identifier)},
            "name": self.name,
            "manufacturer": "Oppo",
            "model": "UDP-20x",
        }
        
        if self._manager.device and self._manager.device.firmware_version:
            info["sw_version"] = self._manager.device.firmware_version

        return info

    async def async_added_to_hass(self) -> None:
        """Handle when an entity is about to be added to Home Assistant."""

        @callback
        def _async_connected(device: OppoDevice) -> None:
            """Handle that a connection was made to a device."""
            self.async_device_connected(device)
            self.async_write_ha_state()

        @callback
        def _async_disconnected() -> None:
            """Handle that a connection to a device was lost."""
            self.async_device_disconnected()
            self.async_write_ha_state()

        @callback
        def _async_client_created(client: OppoClient) -> None:
            """Handle when a client is created (due to reconnect)."""
            self.async_client_created(client)
            self.async_write_ha_state()

        # Connect to manager signals
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, f"{SIGNAL_CONNECTED}_{self._identifier}", _async_connected
            )
        )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, f"{SIGNAL_CLIENT_CREATED}_{self._identifier}", _async_client_created
            )
        )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, f"{SIGNAL_DISCONNECTED}_{self._identifier}", _async_disconnected
            )
        )

    def async_device_connected(self, device: OppoDevice) -> None:
        """Handle when connection is made to device."""

    def async_device_disconnected(self) -> None:
        """Handle when connection was lost to device."""

    def async_client_created(self, client: OppoClient) -> None:
        """Handle when a new client is created (due to reconnections)."""    