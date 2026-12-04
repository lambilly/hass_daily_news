"""Config flow for Daily News."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from .const import (
    DOMAIN,
    DEFAULT_NAME,
    CONF_SCROLL_INTERVAL,
    CONF_API_SOURCE,
    CONF_API_KEY,
    API_SOURCE_SUXUN,
    API_SOURCE_QQLLKM,
    DEFAULT_API_SOURCE,
    DEFAULT_SCROLL_INTERVAL,
)

# 下拉选项：标签走翻译，值用英文常量
API_SOURCE_OPTIONS = {
    API_SOURCE_SUXUN: "api.suxun.site (无需密钥)",
    API_SOURCE_QQLLKM: "qqlykm.cn (需 API Key)",
}

class DailyNewsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Daily News."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        # 仅允许一个实例（已有配置则中止）
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        errors = {}
        
        if user_input is not None:
            api_source = user_input.get(CONF_API_SOURCE, DEFAULT_API_SOURCE)
            api_key = (user_input.get(CONF_API_KEY, "") or "").strip()
            scroll_interval = user_input.get(CONF_SCROLL_INTERVAL, DEFAULT_SCROLL_INTERVAL)

            # 选择 qqlykm 时密钥必填
            if api_source == API_SOURCE_QQLLKM and not api_key:
                errors[CONF_API_KEY] = "api_key_required"

            try:
                scroll_interval = int(scroll_interval)
                if scroll_interval < 5 or scroll_interval > 300:
                    errors[CONF_SCROLL_INTERVAL] = "scroll_interval_range"
            except (ValueError, TypeError):
                errors[CONF_SCROLL_INTERVAL] = "invalid_scroll_interval"

            if not errors:
                return self.async_create_entry(
                    title=DEFAULT_NAME,
                    data={
                        CONF_API_SOURCE: api_source,
                        CONF_API_KEY: api_key,
                        CONF_SCROLL_INTERVAL: scroll_interval,
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self._schema(DEFAULT_API_SOURCE, "", DEFAULT_SCROLL_INTERVAL),
            errors=errors,
        )

    @staticmethod
    def _schema(api_source, api_key, scroll_interval):
        return vol.Schema({
            vol.Required(CONF_API_SOURCE, default=api_source): vol.In(API_SOURCE_OPTIONS),
            vol.Optional(CONF_API_KEY, default=api_key): str,
            vol.Required(CONF_SCROLL_INTERVAL, default=scroll_interval): vol.All(
                vol.Coerce(int), vol.Range(min=5, max=300)
            ),
        })

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Get the options flow for this handler."""
        return DailyNewsOptionsFlow()


class DailyNewsOptionsFlow(config_entries.OptionsFlow):
    """Handle Daily News options."""

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        errors = {}

        if user_input is not None:
            api_source = user_input.get(CONF_API_SOURCE, DEFAULT_API_SOURCE)
            api_key = (user_input.get(CONF_API_KEY, "") or "").strip()
            scroll_interval = user_input.get(CONF_SCROLL_INTERVAL, DEFAULT_SCROLL_INTERVAL)

            if api_source == API_SOURCE_QQLLKM and not api_key:
                errors[CONF_API_KEY] = "api_key_required"

            try:
                scroll_interval = int(scroll_interval)
                if scroll_interval < 5 or scroll_interval > 300:
                    errors[CONF_SCROLL_INTERVAL] = "scroll_interval_range"
            except (ValueError, TypeError):
                errors[CONF_SCROLL_INTERVAL] = "invalid_scroll_interval"

            if not errors:
                # 通知协调器即时生效
                if DOMAIN in self.hass.data and self.config_entry.entry_id in self.hass.data[DOMAIN]:
                    coordinator = self.hass.data[DOMAIN][self.config_entry.entry_id]
                    coordinator.update_api_settings(api_source, api_key)
                    coordinator.update_scroll_interval(scroll_interval)

                return self.async_create_entry(
                    title="",
                    data={
                        CONF_API_SOURCE: api_source,
                        CONF_API_KEY: api_key,
                        CONF_SCROLL_INTERVAL: scroll_interval,
                    },
                )

        current_source = self.config_entry.options.get(
            CONF_API_SOURCE,
            self.config_entry.data.get(CONF_API_SOURCE, DEFAULT_API_SOURCE),
        )
        if current_source not in API_SOURCE_OPTIONS:
            current_source = DEFAULT_API_SOURCE
        current_key = self.config_entry.options.get(
            CONF_API_KEY,
            self.config_entry.data.get(CONF_API_KEY, ""),
        ) or ""
        current_scroll = self.config_entry.options.get(
            CONF_SCROLL_INTERVAL,
            self.config_entry.data.get(CONF_SCROLL_INTERVAL, DEFAULT_SCROLL_INTERVAL),
        )
        try:
            current_scroll = int(current_scroll)
        except (ValueError, TypeError):
            current_scroll = DEFAULT_SCROLL_INTERVAL

        return self.async_show_form(
            step_id="init",
            data_schema=DailyNewsConfigFlow._schema(current_source, current_key, current_scroll),
            errors=errors,
        )
