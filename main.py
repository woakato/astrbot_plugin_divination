import json
from pathlib import Path

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

from .core.hexagram import time_divination
from .core.interpreter import Interpreter


@register(
    "astrbot_plugin_divination",
    "缪缪的小水泡",
    "基于梅花易数与周易六十四卦的算卦插件，支持 LLM 智能意图分类与解卦",
    "v1.2.0",
    "https://github.com/woakato/astrbot_plugin_divination",
)
class DivinationPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context, config)
        self.config = config
        data_path = Path(__file__).parent / "core" / "data" / "gua64.json"
        try:
            with open(data_path, "r", encoding="utf-8") as f:
                self.gua_data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.error("[云岿山卜卦] 加载 gua64.json 失败: %s", str(e))
            self.gua_data = {}
        self.interpreter = Interpreter(self.gua_data)

    async def initialize(self):
        logger.info("[云岿山卜卦] 插件已加载，共载入 %d 卦", len(self.gua_data))

    def _extract_command_arg(self, event: AstrMessageEvent, command_name: str) -> str:
        """从消息中剥离指令前缀，提取参数"""
        raw = (event.message_str or "").strip()
        for prefix in [f"/{command_name}", command_name]:
            if raw.startswith(prefix):
                return raw[len(prefix):].strip()
        return raw.strip()

    @filter.command("算卦")
    async def divine(self, event: AstrMessageEvent):
        """对某件事算卦：/算卦 <你的问题>"""
        text = self._extract_command_arg(event, "算卦")
        if not text:
            yield event.plain_result("请在指令后说出你想问的事，例如：/算卦 我能升职吗")
            return

        # 长度截断
        max_len = self.config.get("max_question_length", 50)
        if len(text) > max_len:
            text = text[:max_len]

        if not self.gua_data:
            yield event.plain_result("卦象数据未加载，请检查插件安装。")
            return

        # 起卦（传入问题文本和用户ID，同一时辰不同用户/不同问题得到不同卦象）
        user_id = event.get_sender_id() or ""
        gua_result = time_divination(question=text, user_id=user_id)

        # LLM 意图分类（失败时自动兜底关键词匹配）
        category = await self.interpreter.llm_classify(
            self.context,
            event,
            text,
        )

        # 生成基础报告
        report = self.interpreter.build_text_report(
            gua_result,
            text,
            category,
            show_full_lines=self.config.get("show_full_lines", False),
            show_changing_detail=self.config.get("show_changing_gua_detail", True),
            show_mutual=self.config.get("show_mutual_gua", True),
            show_ti_yong=self.config.get("show_ti_yong", True),
            show_graph=self.config.get("show_gua_graph", True),
        )

        # 调用 LLM（如启用）
        if self.config.get("enable_llm_interpret", True):
            llm_text = await self.interpreter.llm_interpret(
                self.context,
                event,
                gua_result,
                text,
                category,
                temperature=self.config.get("llm_temperature", 0.7),
                max_tokens=self.config.get("llm_max_tokens", 400),
            )
            if llm_text:
                report += f"\n\n## 📜 智能解读\n{llm_text}"

        # 免责声明
        if self.config.get("show_disclaimer", True):
            report += "\n\n---\n*仅供娱乐参考，请理性看待。*"

        yield event.plain_result(report)

    @filter.command("卦象")
    async def query_gua(self, event: AstrMessageEvent):
        """查询某卦：/卦象 乾为天"""
        text = self._extract_command_arg(event, "卦象")
        if not text:
            yield event.plain_result("请指定卦名，例如：/卦象 乾为天")
            return
        # 模糊匹配
        for gid, info in self.gua_data.items():
            if text in info.get("name", ""):
                md = self.interpreter.build_gua_detail(gid, info)
                yield event.plain_result(md)
                return
        yield event.plain_result(f"未找到含『{text}』的卦名。")

    @filter.command("算卦帮助")
    async def help_cmd(self, event: AstrMessageEvent):
        """显示帮助"""
        text = """# 🔮 云岿山卜卦 使用说明

**主指令**
- `/算卦 <你的问题>`  时间起卦，LLM 智能分类 + 解读你的疑问
- `/卦象 <卦名>`     查询某卦详细资料
- `/算卦帮助`         显示本帮助

**示例**
- `/算卦 我能升职吗`
- `/算卦 这段感情会有结果吗`
- `/卦象 乾为天`

**说明**
- 采用梅花易数·时间起卦法
- 64 卦数据完整，含卦辞、爻辞、白话翻译
- LLM 智能识别问题类别，给出贴合的解读
- 仅供娱乐参考"""
        yield event.plain_result(text)

    async def terminate(self):
        logger.info("[云岿山卜卦] 插件已卸载")
