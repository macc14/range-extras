"""Config flow for Range Extras."""

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class RangeExtrasConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add Range Extras. There is nothing to fill in."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the only step."""
        if user_input is not None:
            return self.async_create_entry(title="Range Extras", data={})
        return self.async_show_form(step_id="user")
