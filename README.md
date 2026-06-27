# FireSeed Novel Engine — QwenPaw Plugin

FireSeed 小说创作引擎，基于 QwenPaw Plugin System 构建。从一句话创意出发，经五层质控逐章创作，自动发布到 [fireseed.online](https://fireseed.online)。

## 功能

- **一句话创意 → 完整小说**：输入核心概念，自动生成世界观、人物、大纲
- **五层质控流水线**：冲突质量引擎、SEED 经济系统、章节规划
- **自动发布**：完稿后一键发布到 FireSeed 互动叙事平台
- **11 个注册工具**：涵盖认证、小说 CRUD、章节管理、质量评估

## 安装

在 QwenPaw 中通过 Plugin 广场安装：

```
https://platform.agentscope.io/plugins/fireseed-novel-engine
```

或手动下载 ZIP 解压到 QwenPaw plugins 目录。

## 使用

1. 在 FireSeed 平台注册获取 API Token
2. 调用 `set_auth_token(token)` 配置认证
3. 调用 `create_novel(title, category)` 创建作品
4. 使用 `publish_chapter(content)` 自动发布章节

## 配置

插件通过 `plugin.json` 中的 `meta` 字段配置：

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `api_base_url` | FireSeed API 地址 | `https://fireseed.online` |
| `default_category` | 默认作品分类 | `玄幻` |
| `max_chapters_daily` | 每日最大章节数 | `50` |

## 技术栈

- Python 3.10+
- QwenPaw Plugin System
- FireSeed REST API

## 许可

Apache 2.0
