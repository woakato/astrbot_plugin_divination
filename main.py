import json
from pathlib import Path

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

from .core.hexagram import coin_divination, number_divination, time_divination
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

    def _trim_question(self, text: str) -> str:
        """按配置截断问题长度"""
        max_len = self.config.get("max_question_length", 50)
        if len(text) > max_len:
            text = text[:max_len]
        return text

    async def _render_report(self, event: AstrMessageEvent, gua_result: dict,
                             question: str) -> str:
        """统一生成完整报告（分类 → 基础报告 → LLM 解读 → 免责声明）"""
        category = await self.interpreter.llm_classify(self.context, event, question)

        report = self.interpreter.build_text_report(
            gua_result,
            question,
            category,
            show_full_lines=self.config.get("show_full_lines", False),
            show_changing_detail=self.config.get("show_changing_gua_detail", True),
            show_mutual=self.config.get("show_mutual_gua", True),
            show_graph=self.config.get("show_gua_graph", True),
            show_ti_yong=self.config.get("show_ti_yong", True),
        )

        if self.config.get("enable_llm_interpret", True):
            llm_text = await self.interpreter.llm_interpret(
                self.context,
                event,
                gua_result,
                question,
                category,
                temperature=self.config.get("llm_temperature", 0.7),
                max_tokens=self.config.get("llm_max_tokens", 400),
            )
            if llm_text:
                report += f"\n\n## 📜 智能解读\n{llm_text}"

        if self.config.get("show_disclaimer", True):
            report += "\n\n---\n*仅供娱乐参考，请理性看待。*"

        return report

    def _check_ready(self, event: AstrMessageEvent):
        """卦象数据是否已加载"""
        if not self.gua_data:
            return event.plain_result("卦象数据未加载，请检查插件安装。")
        return None

    @filter.command("算卦")
    async def divine(self, event: AstrMessageEvent):
        """时间起卦：/算卦 <你的问题>"""
        text = self._extract_command_arg(event, "算卦")
        if not text:
            yield event.plain_result(
                "请在指令后说出你想问的事，例如：/算卦 我能升职吗\n"
                "也可以试试：/数卦 3 8 我能升职吗 或 /铜钱卦 我能升职吗"
            )
            return

        err = self._check_ready(event)
        if err:
            yield err
            return

        text = self._trim_question(text)
        user_id = event.get_sender_id() or ""
        gua_result = time_divination(question=text, user_id=user_id)

        report = await self._render_report(event, gua_result, text)
        yield event.plain_result(report)

    @filter.command("数卦")
    async def divine_by_number(self, event: AstrMessageEvent):
        """报数起卦：/数卦 <数1> <数2> [数3] [问题]"""
        text = self._extract_command_arg(event, "数卦")
        err = self._check_ready(event)
        if err:
            yield err
            return

        tokens = text.split()
        nums = []
        while tokens and len(nums) < 3:
            head = tokens[0]
            if head.lstrip("+-").isdigit():
                nums.append(int(tokens.pop(0)))
            else:
                break

        if len(nums) < 2:
            yield event.plain_result(
                "报数起卦需要至少两个数字：/数卦 <上卦数> <下卦数> [动爻数] [问题]\n"
                "例如：/数卦 3 8 我能升职吗\n"
                "　　　/数卦 7 12 5 这段感情会有结果吗"
            )
            return

        question = self._trim_question(" ".join(tokens).strip())
        user_id = event.get_sender_id() or ""
        n1, n2 = nums[0], nums[1]
        n3 = nums[2] if len(nums) >= 3 else None
        gua_result = number_divination(n1, n2, n3, question=question, user_id=user_id)

        report = await self._render_report(event, gua_result, question or "（未提问，纯数起卦）")
        yield event.plain_result(report)

    @filter.command("铜钱卦")
    async def divine_by_coin(self, event: AstrMessageEvent):
        """铜钱摇卦：/铜钱卦 <你的问题>"""
        text = self._extract_command_arg(event, "铜钱卦")
        err = self._check_ready(event)
        if err:
            yield err
            return

        text = self._trim_question(text)
        user_id = event.get_sender_id() or ""
        gua_result = coin_divination(question=text, user_id=user_id)

        report = await self._render_report(event, gua_result, text or "（未提问，纯摇卦）")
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

**起卦指令**
- `/算卦 <问题>`　　　时间起卦（梅花易数·时间起卦法 + 问念因子）
- `/数卦 <数1> <数2> [数3] [问题]`　报数起卦，如 `/数卦 3 8 我能升职吗`
- `/铜钱卦 <问题>`　　铜钱摇卦（三枚铜钱摇六次，可能出现多动爻或静卦）

**查询指令**
- `/卦象 <卦名>`　　　查询某卦的完整卦辞、爻辞与分类指引
- `/算卦帮助`　　　　显示本帮助

**解读内容**
- 本卦 + 动爻 + 互卦（过程）+ 变卦（结局）
- 六爻卦象图，动爻以 ◀ 动 标注
- 体用断卦：体卦/用卦五行生克 + 月令旺衰 + 吉凶倾向
- LLM 结合问题给出白话解读（可在配置中关闭）

**示例**
- `/算卦 我能升职吗`
- `/数卦 7 12 5 这段感情会有结果吗`
- `/铜钱卦 这次面试能过吗`
- `/卦象 乾为天`

本插件仅供娱乐参考，不构成任何现实决策依据。"""
        yield event.plain_result(text)

    async def terminate(self):
        logger.info("[云岿山卜卦] 插件已卸载")
