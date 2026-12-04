"""Constants for Daily News integration."""

DOMAIN = "daily_news"
DEFAULT_NAME = "每日新闻"
VERSION = "1.2.3"
DEFAULT_SCAN_INTERVAL = 86400  # 24 hours
DEFAULT_SCROLL_INTERVAL = 15  # 15 seconds

CONF_SCROLL_INTERVAL = "scroll_interval"
CONF_API_SOURCE = "api_source"       # 新增：API 来源选择
CONF_API_KEY = "api_key"             # 仅 qqlykm 来源需要

API_SOURCE_SUXUN = "suxun"           # 旧接口 api.suxun.site（无需密钥）
API_SOURCE_QQLLKM = "qqlykm"         # 新接口 qqlykm.cn（需密钥）
DEFAULT_API_SOURCE = API_SOURCE_SUXUN

# 两个接口地址；suxun 需带浏览器 User-Agent 否则 403
API_URL_SUXUN = "http://api.suxun.site/api/sixs?type=json"
API_URL_QQLLKM = "https://qqlykm.cn/api/60s/index?key={}"

ATTR_STATUS = "status"
ATTR_HEAD_IMAGE = "head_image"
ATTR_NEWS_IMAGE = "news_image"
ATTR_WEIYU = "weiyu"
ATTR_NEWS = "news"
ATTR_UPDATE_TIME = "update_time"
ATTR_CURRENT_INDEX = "current_index"
ATTR_TOTAL_NEWS = "total_news"
ATTR_TITLE = "title"
ATTR_SCROLL_INTERVAL = "scroll_interval"

PLATFORMS = ["sensor"]
