# 每日新闻 Home Assistant 集成

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)

一个用于获取和展示每日新闻的 Home Assistant 自定义集成，支持新闻自动滚动显示，并可在多个新闻 API 来源之间切换。

> 当前版本：**1.2.3**

## 功能特点

- 📰 获取每日新闻摘要（标题、图片、微语）
- 🔄 自动滚动显示新闻内容，滚动间隔可调（5–300 秒，默认 15 秒）
- 🔀 **API 来源可切换**：`suxun`（默认，无需密钥）/ `qqlykm`（需 API Key），切换后立即刷新，无需重启
- 🕒 每天 **7 点**（按 HA 配置时区）开始获取；当天失败则每 15 分钟重试，直到成功，次日 7 点再次更新
- 🧩 仅允许添加一个实例，避免重复配置
- 🌐 中文界面

## 安装

### 方法一：通过市场（Marketplace，旧称 HACS）安装（推荐）

1. 确保已安装 **市场 / Marketplace**
2. 在市场中点击「集成」
3. 点击右下角「自定义仓库」
4. 添加仓库：`https://github.com/lambilly/hass_daily_news`
5. 选择分类：集成
6. 搜索「每日新闻」并安装
7. 重启 Home Assistant

### 方法二：手动安装

1. 将 `custom_components/daily_news` 文件夹复制到 Home Assistant 配置目录中
2. 重启 Home Assistant
3. 在「设置 → 设备与服务」中添加集成

## 配置

### 初始设置

1. 在 Home Assistant 中转到「设置 → 设备与服务」
2. 点击「添加集成」
3. 搜索「每日新闻」
4. 按提示完成设置（仅允许一个实例）

### 配置项

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| API 来源 | `suxun`（api.suxun.site，无需密钥）/ `qqlykm`（qqlykm.cn，需 API Key） | `suxun` |
| API 密钥 | 仅当来源选择 `qqlykm` 时必填 | 空 |
| 滚动间隔 | 新闻滚动显示间隔，5–300 秒 | 15 秒 |

### 切换 API 来源

进入「设置 → 设备与服务 → 每日新闻 → 配置」即可切换：

- **suxun（api.suxun.site）**：默认来源，无需密钥。该接口需要浏览器 User-Agent，集成已内置，无需额外设置。
- **qqlykm（qqlykm.cn）**：需填写有效 API Key；密钥失效时接口会返回失败状态。

保存后集成会**立即刷新数据**，不必重启。切换来源时原有的密钥配置会保留，方便来回切换。

## 实体

集成会创建一个设备（名称「新闻数据」）下含两个传感器实体。实体名称为中文，实体 ID 由 Home Assistant 自动生成。

### 每日新闻传感器（名称：每日新闻）

- **状态**：新闻日期（如：2026-12-04）
- **属性**：
  - `title`：标题（"每日新闻"）
  - `status`：API 状态信息
  - `head_image`：头部图片 URL
  - `news_image`：新闻图片 URL
  - `weiyu`：微语内容
  - `news`：所有新闻条目的对象（`news_1`、`news_2` …）
  - `update_time`：新闻日期
  - `total_news`：新闻总条数
  - `scroll_interval`：滚动间隔
  - `last_update`：最近一次更新时间
  - `update_schedule`：更新状态说明
  - `api_source`：当前使用的 API 来源（`suxun` / `qqlykm`）

### 滚动新闻传感器（名称：滚动新闻）

- **状态**：新闻日期（如：2026-12-04）
- **属性**：
  - `current_news`：当前显示的新闻内容
  - `current_index`：当前新闻索引
  - `total_news`：新闻总条数
  - 其余属性与「每日新闻」传感器相同（含 `api_source`）

## 使用示例

### 在卡片中显示（需在市场中安装：Lovelace HTML Jinja2 Template card）

```yaml
type: custom:html-template-card
content: >
  {% set entity = 'sensor.gun_dong_xin_wen' %}<div style="color: white;"><p
  align="left"><h3 style="color: white; margin-bottom: 0px;">【📰{{
  state_attr(entity, 'title') }}】</h3><p align="left"
  style="color: white; font-size: 1.0em; margin-top: 10px;">{{
  state_attr(entity, 'current_news') }}
```

> 提示：`sensor.gun_dong_xin_wen` 为示例实体 ID，请按你实际的「滚动新闻」实体 ID 替换。

## 故障排除

- **集成无法添加**
  - 确保网络连接正常
  - 查看 Home Assistant 日志获取详细错误信息

- **新闻无法显示**
  - 确认当前 API 来源可用：
    - `suxun`：浏览器访问 `http://api.suxun.site/api/sixs?type=json` 应有新闻 JSON 返回
    - `qqlykm`：检查 API Key 是否有效
  - 确认集成所在主机能够访问外网

- **滚动功能不工作**
  - 检查滚动间隔配置（5–300 秒）
  - 在集成选项中重新保存一次即可即时生效

- **切换来源后仍是旧数据**
  - 切换来源会自动刷新；若网络失败会在 15 分钟后重试，也可重载集成强制刷新

## 支持

如果遇到问题或有建议：

1. 查看 Home Assistant 社区
2. 在 GitHub 仓库提交 Issue

## 贡献

欢迎提交 Pull Request 来改进这个集成！

## 许可证

MIT License

## 作者

lambilly

## 捐赠支持

如果您觉得这个集成对您有帮助，欢迎扫描下方的二维码进行捐赠，以支持项目的持续开发和维护：

|    |支付宝 | 微信 |
|----|--------|------|
|扫一扫|![Image](https://github.com/user-attachments/assets/a6d0872c-d14b-4534-ba35-c8e9daeb2849)|![Image](https://github.com/user-attachments/assets/a0bcbb66-978e-4f51-9caf-1c3375155867)|
