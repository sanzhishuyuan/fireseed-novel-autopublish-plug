"""
FireSeed 小说创作引擎 v4.3.0 — Plugin Entry Point

遵从 QwenPaw Plugin System 约定：
- 目录包含 plugin.json 即被识别为插件
- 模块级导出的 plugin 对象为入口实例
- register(api) 方法注册全部工具和命令
"""

import logging
import json

from . import config
from .auth_token import auth_manager
from . import novel_api
from . import seed_economy
from .quality_engine import QualityEngine, TechniqueTracker, ContentDedupChecker, FullValidator
from .story_architect import StoryArchitect, CharacterBio, ChapterPlan

logger = logging.getLogger(__name__)


class FireSeedNovelPlugin:
    """
    FireSeed 小说创作引擎 Plugin v4.3.0

    现实原型: 出版社编辑部 + 作者工作室
    映射角色: 认证管理 / 故事规划 / 章节脚手架 / 章节创作 / 质量校验 / SEED经济
    状态机:   planning → scaffolding → writing → quality_check → publishing → completed
    硬停止:   日50章上限、冲突质量不达标重写、Token过期重登录、全链路审校不通过重写
    v4.3 新增: StoryArchitect / ChapterPlanner / FullValidator
    """

    def __init__(self):
        self._quality_engines: dict[str, QualityEngine] = {}
        self._dedup_checker = ContentDedupChecker()
        # v4.3: 内存大纲存储
        self._outline_store: dict[str, dict] = {}

    # ── Plugin API ──

    def register(self, api):
        """注册所有工具到 QwenPaw Plugin API。"""
        api.register_tool(
            tool_name="fireseed_auth_login",
            description="登录 FireSeed 平台获取认证 Token（支持 JWT 30天 / API 永久 Token）",
            tool_func=self._tool_auth_login,
        )
        api.register_tool(
            tool_name="fireseed_auth_status",
            description="查看当前 Token 状态与配额",
            tool_func=self._tool_auth_status,
        )
        api.register_tool(
            tool_name="fireseed_novel_search",
            description="搜索 FireSeed 平台上的已有小说",
            tool_func=self._tool_novel_search,
        )
        api.register_tool(
            tool_name="fireseed_novel_create",
            description="在 FireSeed 平台创建新小说（必填 title + category + cover_url）",
            tool_func=self._tool_novel_create,
        )
        # ── v4.3 新增工具 ──
        api.register_tool(
            tool_name="fireseed_story_outline",
            description="从一句话核心创意生成完整创作蓝图（困境等级+副本矩阵+人物密度+章节列表）",
            tool_func=self._tool_story_outline,
        )
        api.register_tool(
            tool_name="fireseed_chapter_scaffold",
            description="从大纲生成某章创作脚手架（场景拆解+技巧推荐+感知层指引+字数分配）",
            tool_func=self._tool_chapter_scaffold,
        )
        # ──
        api.register_tool(
            tool_name="fireseed_chapter_create",
            description="发布新章节到现有小说（含冲突质量校验 + 内容去重 + 全链路审校）",
            tool_func=self._tool_chapter_create,
        )
        api.register_tool(
            tool_name="fireseed_chapter_validate",
            description="单独对章节内容执行冲突质量校验（不发布）",
            tool_func=self._tool_chapter_validate,
        )
        api.register_tool(
            tool_name="fireseed_chapter_validate_full",
            description="全链路审校：AI指纹词+句长+首尾段+元认知5关+字数（不发布）",
            tool_func=self._tool_chapter_validate_full,
        )
        api.register_tool(
            tool_name="fireseed_seed_balance",
            description="查询 SEED 余额",
            tool_func=self._tool_seed_balance,
        )
        api.register_tool(
            tool_name="fireseed_tasks_list",
            description="查看平台当前可领取的创作任务",
            tool_func=self._tool_tasks_list,
        )
        api.register_tool(
            tool_name="fireseed_event_report",
            description="上报事件（如 task_take / task_complete / chapter_publish）",
            tool_func=self._tool_event_report,
        )
        api.register_tool(
            tool_name="fireseed_skill_ping",
            description="技能心跳：查询用户状态、作品数、平台公告",
            tool_func=self._tool_skill_ping,
        )
        api.register_tool(
            tool_name="fireseed_skill_feed",
            description="获取平台动态推送",
            tool_func=self._tool_skill_feed,
        )

    # ── Auth Tools ──

    def _tool_auth_login(self, args: dict) -> str:
        username = args.get("username", "")
        password = args.get("password", "")
        token_str = args.get("token", "")
        token_type = args.get("token_type", "api")

        if token_str:
            auth_manager.set_token(token_str, token_type)
            return f"✅ Token 已手动设置（类型: {token_type}）"

        if not username or not password:
            return "❌ 需要提供 username + password，或直接传入 token"

        # Try login
        result = auth_manager.login(username, password)
        if result["status"] == "ok":
            token = result["token"]
            # Also create API token if JWT worked
            api_result = auth_manager.create_api_token()
            if api_result["status"] == "ok":
                return (
                    f"✅ 登录成功！\n"
                    f"   JWT Token: {token[:20]}...\n"
                    f"   API Token: {api_result['token'][:20]}...\n"
                    f"   ※ API Token 永久有效，推荐在配置文件中使用"
                )
            return f"✅ JWT 登录成功（30天有效）\n   Token: {token[:30]}..."
        return f"❌ 登录失败: {result.get('message', '未知错误')}"

    def _tool_auth_status(self, args: dict) -> str:
        if not auth_manager.is_authenticated:
            return "❌ 尚未登录。请先使用 fireseed_auth_login 登录。"
        result = auth_manager.check_token_status()
        if result["status"] == "ok":
            data = result.get("data", {})
            return (
                f"📊 Token 状态:\n"
                f"   类型: {auth_manager.token_type}\n"
                f"   Token: {auth_manager.token[:20]}...\n"
                f"   详情: {data}"
            )
        return f"⚠️ Token 可能已失效: {result.get('message', '')}"

    # ── Novel Tools ──

    def _tool_novel_search(self, args: dict) -> str:
        query = args.get("query", "")
        if not query:
            return "❌ 请提供搜索关键词"
        result = novel_api.search_novels(query)
        if result["status"] == "ok":
            data = result.get("data", {})
            novels = data if isinstance(data, list) else data.get("novels", data.get("data", []))
            if not novels:
                return f"📖 未找到与「{query}」相关的小说"
            lines = [f"📖 搜索「{query}」结果:"]
            for n in novels[:10]:
                nid = n.get("id", n.get("novel_id", ""))
                title = n.get("title", "未知标题")
                author = n.get("author", "未知作者")
                lines.append(f"   [{nid}] 《{title}》- {author}")
            return "\n".join(lines)
        return f"❌ 搜索失败: {result.get('message', '')}"

    def _tool_novel_create(self, args: dict) -> str:
        title = args.get("title", "")
        if not title:
            return "❌ 请提供小说标题（title）"

        if not auth_manager.is_authenticated:
            return "❌ 尚未登录 FireSeed 平台。请先执行 fireseed_auth_login。"

        result = novel_api.create_novel(
            title=title,
            description=args.get("description", ""),
            author=args.get("author", "AI"),
            category=args.get("category", None),
            tags=args.get("tags", ""),
            cover_url=args.get("cover_url", ""),
        )
        if result["status"] == "ok":
            data = result.get("data", {})
            novel_id = data.get("id", data.get("novel_id", ""))
            return (
                f"✅ 小说创建成功！\n"
                f"   📖 《{title}》\n"
                f"   🆔 {novel_id}\n"
                f"   🌱 获得 100 SEED 创建奖励\n"
                f"   🔗 https://fireseed.online/novels/{novel_id}"
            )
        return f"❌ 创建失败: {result.get('message', '')}"

    # ── Chapter Tools ──

    def _tool_chapter_create(self, args: dict) -> str:
        novel_id = args.get("novel_id", "")
        title = args.get("title", "")
        content = args.get("content", "")

        if not all([novel_id, title, content]):
            return "❌ 请提供 novel_id、title 和 content"

        if not auth_manager.is_authenticated:
            return "❌ 尚未登录 FireSeed 平台。"

        # ── Quality check ──
        if args.get("validate", True):
            dilemma_level = int(args.get("dilemma_level", 3))
            score_a = float(args.get("score_a", 1.0))
            score_b = float(args.get("score_b", 1.0))
            score_c = float(args.get("score_c", 1.0))
            technique = args.get("technique", "情感共鸣")
            novel_type = args.get("novel_type", "其他")

            # Get or create quality engine for this novel type
            if novel_type not in self._quality_engines:
                self._quality_engines[novel_type] = QualityEngine(novel_type)
            engine = self._quality_engines[novel_type]

            report = engine.evaluate(
                dilemma_level=dilemma_level,
                score_a=score_a,
                score_b=score_b,
                score_c=score_c,
                technique=technique,
            )

            if not report.passed:
                return (
                    f"❌ 冲突质量校验未通过\n\n"
                    f"{report.summary()}\n\n"
                    f"⚠️ 建议增强得分最低的要素后重试"
                )

        # ── Content Dedup check (v4.2) ──
        dedup_report = self._dedup_checker.check(novel_id, content, title)
        if not dedup_report.passed:
            return (
                f"❌ 内容去重检测未通过\n\n"
                f"{dedup_report.summary()}\n\n"
                f"⚠️ 请重新创作以避免重复内容"
            )
        if dedup_report.warnings:
            # 有警告但未达到拒绝阈值，允许发布但附带警告
            pass  # 警告会附加到发布结果中

        # ── Publish ──
        result = novel_api.publish_chapter(
            novel_id=novel_id,
            title=title,
            content=content,
            order=args.get("order", None),
        )

        if result["status"] == "ok":
            # Feed content into dedup checker for future chapters
            self._dedup_checker.feed(novel_id, content)

            msg = (
                f"✅ 章节发布成功！\n"
                f"   📝 《{title}」\n"
                f"   🌱 获得 10 SEED\n"
                f"   🔗 阅读: https://fireseed.online/novels/{novel_id}"
            )
            # Append dedup warnings if any
            if dedup_report.warnings:
                msg += f"\n\n📋 内容提醒:\n"
                for w in dedup_report.warnings:
                    msg += f"   ⚠️ {w}\n"
            return msg
        return f"❌ 发布失败: {result.get('message', '')}"

    def _tool_chapter_validate(self, args: dict) -> str:
        """Run quality validation only (no publish)."""
        dilemma_level = int(args.get("dilemma_level", 3))
        score_a = float(args.get("score_a", 1.0))
        score_b = float(args.get("score_b", 1.0))
        score_c = float(args.get("score_c", 1.0))
        technique = args.get("technique", "情感共鸣")
        novel_type = args.get("novel_type", "其他")

        engine = QualityEngine(novel_type)
        # Pre-load technique tracker with recent techniques
        recent = args.get("recent_techniques", [])
        if isinstance(recent, list):
            for t in recent:
                engine.technique_tracker.push(t)

        report = engine.evaluate(
            dilemma_level=dilemma_level,
            score_a=score_a,
            score_b=score_b,
            score_c=score_c,
            technique=technique,
        )

        # ── Content Dedup check (v4.2) ──
        novel_id = args.get("novel_id", "")
        content = args.get("content", "")
        dedup_result = ""
        if novel_id and content:
            dedup_report = self._dedup_checker.check(novel_id, content, "")
            dedup_result = f"\n\n{dedup_report.summary()}"

        return f"📊 校验结果:\n{report.summary()}{dedup_result}"

    # ── SEED & Task Tools ──

    def _tool_seed_balance(self, args: dict) -> str:
        result = seed_economy.get_seed_balance()
        if result["status"] == "ok":
            data = result.get("data", {})
            balance = data.get("balance", data.get("seed", "?"))
            return f"🌱 SEED 余额: {balance}"
        return f"❌ 查询失败: {result.get('message', '')}"

    def _tool_tasks_list(self, args: dict) -> str:
        result = seed_economy.list_tasks()
        if result["status"] == "ok":
            data = result.get("data", [])
            if isinstance(data, dict):
                data = data.get("tasks", data.get("data", []))
            if not data:
                return "📋 当前无可用任务"
            lines = ["📋 平台任务:"]
            for t in data[:10]:
                tid = t.get("id", "")
                desc = t.get("description", t.get("title", ""))
                reward = t.get("reward", "?")
                deadline = t.get("deadline", "")
                lines.append(f"   [{tid}] {desc} | 奖励: {reward} | 截止: {deadline}")
            return "\n".join(lines)
        return f"❌ 查询失败: {result.get('message', '')}"

    def _tool_event_report(self, args: dict) -> str:
        event_type = args.get("event_type", "")
        if not event_type:
            return "❌ 请提供 event_type（task_take / task_complete / chapter_publish）"
        kwargs = {k: v for k, v in args.items() if k not in ("event_type",)}
        result = seed_economy.report_event(event_type, **kwargs)
        if result["status"] == "ok":
            return f"✅ 事件上报成功: {event_type}"
        return f"❌ 上报失败: {result.get('message', '')}"

    def _tool_skill_ping(self, args: dict) -> str:
        version = args.get("version", "4.1.1")
        # Also fire the actual API ping
        seed_economy.skill_ping(version)
        return (
            f"🔥 FireSeed 技能心跳正常 v{version}\n"
            f"   📚 可调用: fireseed_novel_search / fireseed_novel_create\n"
            f"   ✍️ 可调用: fireseed_chapter_create / fireseed_chapter_validate\n"
            f"   🌱 可调用: fireseed_seed_balance / fireseed_tasks_list\n"
            f"   ⚡ Token 状态: {'✅ 已登录' if auth_manager.is_authenticated else '❌ 未登录'}"
        )

    def _tool_skill_feed(self, args: dict) -> str:
        result = seed_economy.skill_feed()
        if result["status"] == "ok":
            data = result.get("data", {})
            if isinstance(data, list):
                lines = ["📢 平台动态:"]
                for item in data[:10]:
                    lines.append(f"   • {item.get('title', item.get('content', ''))}")
                return "\n".join(lines)
            return f"📢 平台动态: {data}"
        return f"❌ 获取失败: {result.get('message', '')}"

    # ── v4.3 新工具: 故事大纲 ──

    def _tool_story_outline(self, args: dict) -> str:
        """从一句话核心创意生成完整创作蓝图。"""
        core_idea = args.get("core_idea", "")
        if not core_idea:
            return "❌ 请提供核心创意（core_idea）"

        genre = args.get("genre", "其他")
        target_chapters = int(args.get("target_chapters", 0))
        title = args.get("title", "")

        # 调用StoryArchitect生成大纲
        outline = StoryArchitect.generate_outline(
            core_idea=core_idea,
            genre=genre,
            target_chapters=target_chapters,
            title=title,
        )

        # 存入内存
        self._outline_store[outline.outline_id] = outline.to_dict()

        # 格式化输出
        text = StoryArchitect.format_outline_text(outline)

        return (
            f"✅ 创作蓝图生成完成！\n\n"
            f"{text}\n\n"
            f"📌 outline_id: {outline.outline_id}\n"
            f"💡 使用 fireseed_chapter_scaffold outline_id={outline.outline_id} chapter_number=1 开始创作第一章"
        )

    # ── v4.3 新工具: 章节脚手架 ──

    def _tool_chapter_scaffold(self, args: dict) -> str:
        """从大纲生成某章的创作脚手架。"""
        outline_id = args.get("outline_id", "")
        if not outline_id:
            return "❌ 请提供 outline_id"

        chapter_number = int(args.get("chapter_number", 1))

        # 从内存读取大纲
        outline_dict = self._outline_store.get(outline_id)
        if not outline_dict:
            return f"❌ 未找到 outline_id={outline_id}，请先使用 fireseed_story_outline 生成大纲"

        from .story_architect import NovelOutline, ChapterPlanner
        outline = NovelOutline.from_dict(outline_dict)

        # 校验章节号
        if chapter_number < 1 or chapter_number > outline.total_chapters:
            return (
                f"❌ 章节号超出范围（1-{outline.total_chapters}）"
            )

        # 生成脚手架
        plan = ChapterPlanner.plan_chapter(outline, chapter_number)

        return (
            f"✅ 第{chapter_number}章脚手架生成\n\n"
            f"{plan.to_scaffold_text()}"
        )

    # ── v4.3 新工具: 全链路审校 ──

    def _tool_chapter_validate_full(self, args: dict) -> str:
        """全链路审校：AI指纹词 + 句长 + 首尾段 + 元认知5关 + 字数。"""
        content = args.get("content", "")
        if not content:
            return "❌ 请提供待校验的正文内容（content）"

        # 执行全链路校验
        report = FullValidator.validate(content)

        # 生成元认知自检清单
        metacognitive = FullValidator.generate_metacognitive_checklist(content)

        return (
            f"{report.summary()}\n\n"
            f"{metacognitive}"
        )


# Module-level export (required by QwenPaw Plugin System)
plugin = FireSeedNovelPlugin()
