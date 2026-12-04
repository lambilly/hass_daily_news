"""The Daily News integration."""
import asyncio
import logging
from datetime import timedelta
import re

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    API_SOURCE_SUXUN,
    API_SOURCE_QQLLKM,
    DEFAULT_API_SOURCE,
    API_URL_SUXUN,
    API_URL_QQLLKM,
    CONF_API_SOURCE,
    CONF_API_KEY,
    CONF_SCROLL_INTERVAL,
    DEFAULT_SCROLL_INTERVAL,
    PLATFORMS,
    VERSION,
)

_LOGGER = logging.getLogger(__name__)

# suxun 接口需要浏览器 User-Agent，否则返回 403
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    )
}

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Daily News from a config entry."""
    
    # 读取配置（优先 options，其次 data，最后默认值）
    def _conf(key, default):
        return entry.options.get(key, entry.data.get(key, default))
    
    api_source = _conf(CONF_API_SOURCE, DEFAULT_API_SOURCE)
    if api_source not in (API_SOURCE_SUXUN, API_SOURCE_QQLLKM):
        api_source = DEFAULT_API_SOURCE
    api_key = _conf(CONF_API_KEY, "") or ""
    
    # 获取滚动间隔配置
    scroll_interval = DEFAULT_SCROLL_INTERVAL
    try:
        scroll_interval = int(_conf(CONF_SCROLL_INTERVAL, DEFAULT_SCROLL_INTERVAL))
        if scroll_interval < 5:
            scroll_interval = 5
        elif scroll_interval > 300:
            scroll_interval = 300
    except (ValueError, TypeError, KeyError):
        scroll_interval = DEFAULT_SCROLL_INTERVAL
    
    coordinator = DailyNewsDataCoordinator(hass, entry, api_source, api_key, scroll_interval)
    
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator
    
    # 创建设备
    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name="新闻数据",
        manufacturer="Node-RED",
        model="每日新闻",
        sw_version=VERSION,
    )
    
    # 立即进行第一次数据更新
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        coordinator.data = coordinator._get_default_data()
    
    # 先启动后台任务，再转发平台 setup。
    # 若任务启动失败，sensor 平台尚未 setup，重试时不会报 "already been setup"。
    coordinator.start_scheduled_updates()
    coordinator.start_scrolling()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    coordinator.stop_scheduled_updates()
    coordinator.stop_scrolling()
    
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok


class DailyNewsDataCoordinator(DataUpdateCoordinator):
    """Class to manage fetching Daily News data."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api_source: str,
                 api_key: str, scroll_interval: int):
        """Initialize."""
        self.entry = entry
        self.api_source = api_source
        self.api_key = api_key.strip() if api_key else ""
        self.scroll_interval = scroll_interval
        self.scroll_task = None
        self.update_task = None
        self.current_news_index = 0
        self.today_success = False
        self.today_date = None
        
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            # 定时更新由 _scheduled_updates 在每日 7 点后驱动，
            # 关闭协调器自带的 24 小时轮询以避免双重更新互相干扰。
            update_interval=None,
        )

    def _get_request(self):
        """返回 (url, headers)。"""
        if self.api_source == API_SOURCE_QQLLKM:
            return API_URL_QQLLKM.format(self.api_key), None
        return API_URL_SUXUN, _HEADERS

    def _get_default_data(self):
        """Get default data when API fails."""
        today_date = dt_util.now().strftime("%Y-%m-%d")
        return {
            "title": "每日新闻",
            "date": today_date,
            "status": "等待更新",
            "head_image": "暂无图片",
            "news_image": "暂无图片",
            "weiyu": "暂无微语",
            "news": {},
            "total_news": 0,
            "scroll_interval": self.scroll_interval,
            "last_update": "从未更新",
            "update_schedule": "每日7点开始更新",
            "api_source": self.api_source,
        }

    async def _async_update_data(self):
        """Fetch data from API."""
        # 检查是否需要重置每日计数器
        self._check_reset_daily_counters()
        
        # qqlykm 来源必须有密钥
        if self.api_source == API_SOURCE_QQLLKM and not self.api_key:
            _LOGGER.error("API来源为 qqlykm，但未配置 API Key")
            default_data = self._get_default_data()
            default_data["status"] = "未配置 API Key，请在选项中填写"
            default_data["last_update"] = dt_util.now().strftime("%Y-%m-%d %H:%M:%S")
            default_data["update_schedule"] = "等待配置 API Key"
            return default_data
        
        url, headers = self._get_request()
        
        try:
            session = async_get_clientsession(self.hass)
            
            async with asyncio.timeout(15):
                response = await session.get(url, headers=headers)
                
                if response.status == 200:
                    data = await response.json()
                    
                    if self._is_success(data):
                        processed_data = self._process_data(data)
                        processed_data["last_update"] = dt_util.now().strftime("%Y-%m-%d %H:%M:%S")
                        processed_data["update_schedule"] = "更新成功"
                        self.today_success = True
                        _LOGGER.info("API更新成功 (来源: %s)", self.api_source)
                        return processed_data
                    else:
                        _LOGGER.warning("API返回失败状态: %s", data.get("msg", data))
                        default_data = self._get_default_data()
                        default_data["status"] = "API返回失败，请检查密钥或稍后重试"
                        default_data["last_update"] = dt_util.now().strftime("%Y-%m-%d %H:%M:%S")
                        default_data["update_schedule"] = "更新失败，15分钟后重试"
                        return default_data
                else:
                    _LOGGER.warning("API请求失败，状态码: %s", response.status)
                    default_data = self._get_default_data()
                    default_data["status"] = f"API请求失败({response.status})"
                    default_data["last_update"] = dt_util.now().strftime("%Y-%m-%d %H:%M:%S")
                    default_data["update_schedule"] = "更新失败，15分钟后重试"
                    return default_data
                    
        except asyncio.TimeoutError:
            _LOGGER.warning("API请求超时")
            default_data = self._get_default_data()
            default_data["status"] = "请求超时"
            default_data["last_update"] = dt_util.now().strftime("%Y-%m-%d %H:%M:%S")
            default_data["update_schedule"] = "更新失败，15分钟后重试"
            return default_data
        except Exception as err:
            _LOGGER.warning("API更新失败: %s", err)
            default_data = self._get_default_data()
            default_data["status"] = f"更新失败: {str(err)[:50]}"
            default_data["last_update"] = dt_util.now().strftime("%Y-%m-%d %H:%M:%S")
            default_data["update_schedule"] = "更新失败，15分钟后重试"
            return default_data

    def _is_success(self, data):
        """判断不同来源的返回是否成功。"""
        if self.api_source == API_SOURCE_QQLLKM:
            return bool(data.get("success", False))
        return data.get("code") == 200

    def _check_reset_daily_counters(self):
        """检查并重置每日计数器."""
        today = dt_util.now().strftime("%Y-%m-%d")
        
        if self.today_date != today:
            # 新的一天，重置成功标记
            self.today_date = today
            self.today_success = False
            _LOGGER.info("新的一天开始: %s", today)

    def _process_data(self, data):
        """按所选来源解析数据。"""
        if self.api_source == API_SOURCE_QQLLKM:
            return self._process_qqlykm(data)
        return self._process_suxun(data)

    def _process_suxun(self, data):
        """解析 api.suxun.site 返回。"""
        def format_news_content(text):
            if not text:
                return ""
            return (text
                .replace("、", ". ")
                .replace("  ", " ")
                .strip()[:200])

        def is_valid_date(date_str):
            return bool(re.match(r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$", date_str))
        
        news_list = data.get("news", [])
        news_object = {}
        for index, item in enumerate(news_list):
            news_object[f"news_{index+1}"] = format_news_content(str(item))
        
        today_date = dt_util.now().strftime("%Y-%m-%d")
        api_date = data.get("date", "")
        
        return {
            "title": "每日新闻",
            "date": api_date if is_valid_date(api_date) else today_date,
            "status": (data.get("msg", "更新成功") or "更新成功")[:50],
            "head_image": data.get("head_image", "暂无图片") or "暂无图片",
            "news_image": data.get("image", "暂无图片") or "暂无图片",
            "weiyu": (data.get("weiyu", "暂无微语") or "暂无微语")[:100],
            "news": news_object,
            "total_news": len(news_list),
            "scroll_interval": self.scroll_interval,
            "api_source": self.api_source,
        }

    def _process_qqlykm(self, data):
        """解析 qqlykm.cn 返回。"""
        api_data = data.get("data", {}) or {}
        news_list = api_data.get("news", [])
        weiyu = api_data.get("weiyu", "暂无微语")
        date = api_data.get("date", dt_util.now().strftime("%Y-%m-%d"))
        
        if weiyu and weiyu != "暂无微语" and not weiyu.startswith("【微语】"):
            weiyu = f"【微语】{weiyu}"
        
        news_object = {}
        for index, item in enumerate(news_list, 1):
            text = str(item)
            cleaned = re.sub(r'^\d+[、.]\s*', '', text)
            news_object[f"news_{index}"] = f"{index}. {cleaned.strip()[:200]}"
        
        return {
            "title": "每日新闻",
            "date": date,
            "status": "更新成功",
            "head_image": "暂无图片",
            "news_image": "暂无图片",
            "weiyu": weiyu[:100],
            "news": news_object,
            "total_news": len(news_list),
            "scroll_interval": self.scroll_interval,
            "api_source": self.api_source,
        }

    def start_scheduled_updates(self):
        """启动定时更新任务 - 每天7点开始，失败则15分钟重试."""
        self.stop_scheduled_updates()
        # 用 hass.async_create_task：签名稳定，且由 HA 跟踪；传入 name 便于日志定位
        self.update_task = self.hass.async_create_task(
            self._scheduled_updates(), "daily_news scheduled updates"
        )

    def stop_scheduled_updates(self):
        """停止定时更新任务."""
        if self.update_task:
            self.update_task.cancel()
            self.update_task = None

    async def _scheduled_updates(self):
        """处理定时更新 - 每天7点开始，失败则15分钟重试."""
        _LOGGER.info("开始定时更新任务 (来源: %s)", self.api_source)
        
        while True:
            now = dt_util.now()
            current_hour = now.hour
            
            # 重置每日计数器
            self._check_reset_daily_counters()
            
            # 如果现在是7点或之后，且今天还没有成功更新
            if current_hour >= 7 and not self.today_success:
                # 尝试更新
                _LOGGER.info("尝试更新新闻数据")
                
                try:
                    await self.async_refresh()
                except Exception as err:
                    _LOGGER.warning("更新失败: %s", err)
                
                # 等待15分钟后重试
                await asyncio.sleep(15 * 60)
                
            elif current_hour < 7:
                # 还未到7点，计算到7点的等待时间
                today_7am = now.replace(hour=7, minute=0, second=0, microsecond=0)
                wait_seconds = (today_7am - now).total_seconds()
                
                if wait_seconds > 0:
                    _LOGGER.info("等待到7点开始更新，剩余%.0f秒", wait_seconds)
                    await asyncio.sleep(wait_seconds)
                else:
                    # 已经过了7点，立即尝试
                    continue
            else:
                # 今天已经成功更新，等待到明天7点
                tomorrow_7am = now.replace(hour=7, minute=0, second=0, microsecond=0) + timedelta(days=1)
                wait_seconds = (tomorrow_7am - now).total_seconds()
                
                _LOGGER.info("今日已成功更新，下一次更新将在明天7点，等待%.0f秒", wait_seconds)
                await asyncio.sleep(wait_seconds)
            
    def start_scrolling(self):
        """启动新闻滚动任务."""
        self.stop_scrolling()
        self.scroll_task = self.hass.async_create_task(
            self._scroll_news(), "daily_news scrolling"
        )

    def stop_scrolling(self):
        """停止新闻滚动任务."""
        if self.scroll_task:
            self.scroll_task.cancel()
            self.scroll_task = None

    async def _scroll_news(self):
        """滚动显示新闻."""
        while True:
            await asyncio.sleep(self.scroll_interval)
            
            if self.data and "news" in self.data:
                news_count = self.data.get("total_news", 0)
                
                if news_count > 0:
                    self.current_news_index = (self.current_news_index % news_count) + 1
                    # 通知传感器更新
                    self.async_set_updated_data(self.data)

    def get_current_news(self):
        """获取当前滚动新闻."""
        if not self.data or "news" not in self.data:
            return "等待数据", 0, 0
            
        news_data = self.data["news"]
        total_news = self.data.get("total_news", 0)
        
        if total_news == 0:
            return "暂无新闻", 0, 0
            
        current_key = f"news_{self.current_news_index}"
        current_news = news_data.get(current_key, "暂无新闻")
        
        return current_news, self.current_news_index, total_news

    def update_scroll_interval(self, new_interval: int):
        """更新滚动间隔."""
        try:
            new_interval = int(new_interval)
            
            if new_interval < 5:
                new_interval = 5
            elif new_interval > 300:
                new_interval = 300
            
            self.scroll_interval = new_interval
            
            # 更新数据中的滚动间隔
            if self.data:
                self.data["scroll_interval"] = new_interval
            
            # 重启滚动任务
            self.stop_scrolling()
            self.start_scrolling()
            
            _LOGGER.info("滚动间隔更新为 %s 秒", new_interval)
            
        except (ValueError, TypeError):
            _LOGGER.error("更新滚动间隔失败")

    def update_api_settings(self, api_source: str, api_key: str):
        """更新 API 来源与密钥，并立即刷新。"""
        if api_source in (API_SOURCE_SUXUN, API_SOURCE_QQLLKM):
            self.api_source = api_source
        self.api_key = (api_key or "").strip()
        
        # 重置成功标记，强制立即更新
        self.today_success = False
        self.today_date = None
        
        self.hass.async_create_task(self.async_refresh(), "daily_news api refresh")
        _LOGGER.info("API 设置已更新 (来源: %s)", self.api_source)
