import hashlib
import json
from datetime import datetime
from pathlib import Path

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

from .core.hexagram import coin_divination, number_divination, time_divination
from .core.history import History
from .core.interpreter import Interpreter, METHOD_NAMES


@register(
    "astrbot_plugin_divination",
    "缪缪的小水泡",
    "基于梅花易数与周易六十四卦的算卦插件，支持体用断卦、互卦、五行旺衰、多种起卦方式与 LLM 智能解读",
    "v1.2.0.1",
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
        self.history = History()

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

    def _record_history(self, event: AstrMessageEvent, gua_result: dict,
                        question: str, category: str = "") -> None:
        """写入卦历（失败不影响主流程）"""
        if not self.config.get("enable_history", True):
            return
        try:
            ben = self.interpreter.get_gua(gua_result["ben_gua_id"])
            bian = self.interpreter.get_gua(gua_result["bian_gua_id"])
            ty = self.interpreter.analyze_ti_yong(gua_result)
            dong_yaos = gua_result.get("dong_yaos") or (
                [gua_result["dong_yao"]] if gua_result.get("dong_yao") else []
            )
            self.history.add(
                event.get_sender_id() or "",
                {
                    "ts": gua_result.get("timestamp", ""),
                    "method": METHOD_NAMES.get(gua_result.get("method", "time"), ""),
                    "question": question or "（未提问）",
                    "ben": ben.get("name", ""),
                    "bian": bian.get("name", ""),
                    "dong": "、".join(str(y) for y in dong_yaos) if dong_yaos else "静卦",
                    "level": ty.get("level", ""),
                },
            )
        except Exception as e:
            logger.warning("[云岿山卜卦] 写入卦历失败: %s", str(e))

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
        self._record_history(event, gua_result, text)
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
        self._record_history(event, gua_result, question)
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
        self._record_history(event, gua_result, text)
        yield event.plain_result(report)

    @filter.command("今日卦")
    async def daily_gua(self, event: AstrMessageEvent):
        """每日一卦：同一用户当天结果固定"""
        err = self._check_ready(event)
        if err:
            yield err
            return

        user_id = event.get_sender_id() or ""
        today = datetime.now().strftime("%Y-%m-%d")
        # 以「用户 + 日期」为种子，当天内结果稳定
        seed = f"{user_id}:{today}".encode("utf-8")
        offset = int(hashlib.md5(seed).hexdigest()[:4], 16)
        now = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
        gua_result = time_divination(
            question=f"今日运势:{today}:{offset}", user_id=user_id, now=now
        )
        gua_result["timestamp"] = today
        gua_result["shichen_name"] = ""

        report = await self._render_report(event, gua_result, f"今日运势（{today}）")
        yield event.plain_result(report)

    @filter.command("卦历")
    async def history_cmd(self, event: AstrMessageEvent):
        """查看历史起卦记录"""
        user_id = event.get_sender_id() or ""
        records = self.history.recent(user_id, limit=8)
        if not records:
            yield event.plain_result("你还没有起过卦，试试 /算卦 今日诸事如何")
            return

        lines = ["# 📜 我的卦历", ""]
        for i, r in enumerate(records, 1):
            lines.append(
                f"{i}. **{r.get('ts', '')}** · {r.get('method', '')}"
                f"\n   问：{r.get('question', '')}"
                f"\n   得：{r.get('ben', '')} → {r.get('bian', '')}"
                f"（动爻 {r.get('dong', '')}）｜{r.get('level', '')}"
            )
        lines.append("")
        lines.append("*仅保留最近 8 条记录*")
        yield event.plain_result("\n".join(lines))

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
- `/今日卦`　　　　　每日一卦，当天结果固定

**查询指令**
- `/卦象 <卦名>`　　　查询某卦的完整卦辞、爻辞与分类指引
- `/卦历`　　　　　　查看自己最近的起卦记录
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
- `/今日卦`
- `/卦象 乾为天`

本插件仅供娱乐参考，不构成任何现实决策依据。"""
        yield event.plain_result(text)

    async def terminate(self):
        logger.info("[云岿山卜卦] 插件已卸载")
