"""
解卦模块：加载卦数据、分类问题、生成报告、LLM 解读
"""

import json
from pathlib import Path
from typing import Optional

from .wuxing import analyze_ti_yong, format_ti_yong_section
from .hexagram import lines_of

# 爻画符号
YANG_LINE = "━━━━━━"
YIN_LINE = "━━　━━"


# 问题分类候选类别
VALID_CATEGORIES = ["事业", "感情", "财运", "健康", "出行", "综合"]

# 保留关键词词典作为 LLM 分类失败时的兜底
CATEGORY_KEYWORDS = {
    "事业": ["工作", "事业", "升职", "晋升", "跳槽", "面试", "项目", "学业", "考试", "考研", "高考", "offer", "离职", "转行", "创业", "公务员", "考公", "实习", "求职", "换工作"],
    "感情": ["感情", "恋爱", "对象", "暗恋", "表白", "分手", "复合", "婚姻", "结婚", "异性", "爱情", "姻缘", "桃花", "相亲", "脱单", "前任", "老公", "老婆", "另一半", "缘分"],
    "财运": ["财运", "投资", "股票", "理财", "生意", "赚钱", "破财", "彩票", "买房", "基金", "工资", "涨薪", "副业", "贷款", "借钱", "存款"],
    "健康": ["健康", "身体", "疾病", "手术", "康复", "病情", "生病", "体检", "失眠", "减肥", "养生", "怀孕"],
    "出行": ["出行", "旅行", "搬家", "出差", "回家", "远行", "出国", "旅游", "自驾", "签证", "移民"],
}


def classify_question(q: str) -> str:
    """关键词兜底分类，无匹配则返回'综合'（作为 LLM 分类失败时的 fallback）"""
    for cat, kws in CATEGORY_KEYWORDS.items():
        if any(kw in q for kw in kws):
            return cat
    return "综合"


def yao_name(line_info: dict, idx: int) -> str:
    """从爻辞文本取爻名（如 '初九' '六二'），取不到则按位置兜底"""
    text = (line_info or {}).get("text", "")
    for sep in ("：", ":"):
        if sep in text:
            return text.split(sep)[0].strip()
    return f"{['初', '二', '三', '四', '五', '上'][idx]}"


def build_gua_graph(lines: list, dong_yaos: list = None, ben_lines_info: list = None) -> str:
    """
    渲染六爻卦象图（自下而上，符合周易读卦习惯）。
    阳爻 ━━━━━━，阴爻 ━━　━━，动爻后标 ◀ 动。
    """
    dong_yaos = set(dong_yaos or [])
    out = []
    for i in range(6):
        mark = YANG_LINE if lines[i] else YIN_LINE
        name = ""
        if ben_lines_info and i < len(ben_lines_info):
            name = yao_name(ben_lines_info[i], i)
        prefix = f"- {name} " if name else "- "
        suffix = "  ◀ 动" if (i + 1) in dong_yaos else ""
        out.append(f"{prefix}{mark}{suffix}")
    return "\n".join(out)


class Interpreter:
    """解卦器：负责查数据、拼报告、调 LLM"""

    def __init__(self, gua_data: dict):
        self.gua_data = gua_data

    async def llm_classify(
        self,
        context,
        event,
        question: str,
        temperature: float = 0.0,
        max_tokens: int = 20,
    ) -> str:
        """
        调用 LLM 对用户问题进行意图分类。

        返回值：'事业' | '感情' | '财运' | '健康' | '出行' | '综合'
        如果 LLM 调用失败或返回不可识别的结果，回退到关键词兜底分类。
        """
        categories_str = "、".join(VALID_CATEGORIES)
        prompt = (
            f"你是一个算卦分类助手。请根据用户的问题，判断它最属于以下哪个类别：\n"
            f"{categories_str}\n\n"
            f"用户问题：{question}\n\n"
            f"请只回答一个类别名称，不要输出任何其他内容。"
        )

        try:
            # 尝试新 API (v4.5.7+)
            try:
                umo = event.unified_msg_origin if event else None
                provider_id = await context.get_current_chat_provider_id(umo=umo) if umo else None
                if provider_id:
                    kwargs = {"chat_provider_id": provider_id, "prompt": prompt}
                    if temperature is not None:
                        kwargs["temperature"] = temperature
                    if max_tokens:
                        kwargs["max_tokens"] = max_tokens
                    llm_resp = await context.llm_generate(**kwargs)
                    text = (llm_resp.completion_text or "").strip()
                    for cat in VALID_CATEGORIES:
                        if cat in text:
                            return cat
            except Exception:
                pass

            # 回退旧 API
            provider = await context.get_using_provider_async()
            if provider is not None:
                response = await provider.text_chat(
                    prompt=prompt,
                    session_id=None,
                    contexts=[],
                )
                text = (response.completion_text or "").strip()
                for cat in VALID_CATEGORIES:
                    if cat in text:
                        return cat
        except Exception:
            pass

        # 最终兜底：关键词匹配
        return classify_question(question)

    def get_gua(self, gua_id: int) -> dict:
        """根据卦号获取卦数据"""
        return self.gua_data.get(str(gua_id), {})

    def analyze_ti_yong(self, gua_result: dict) -> dict:
        """对起卦结果做体用五行分析，返回 analyze_ti_yong 的结果"""
        try:
            return analyze_ti_yong(
                gua_result.get("ti_bagua", ""),
                gua_result.get("yong_bagua", ""),
                gua_result.get("month", 1),
                gua_result.get("bian_yong_bagua", ""),
            )
        except Exception:
            return {}

    def build_text_report(
        self,
        gua_result: dict,
        question: str,
        category: str,
        show_full_lines: bool = False,
        show_changing_detail: bool = True,
        show_mutual: bool = True,
        show_ti_yong: bool = True,
        show_graph: bool = True,
    ) -> str:
        """
        构建基础 Markdown 文本报告。

        参数:
            gua_result: time_divination() 的返回值
            question: 用户问题
            category: 问题分类
            show_full_lines: 是否展示完整六爻
            show_changing_detail: 是否展示变卦详细卦辞
            show_mutual: 是否展示互卦（事情中段过程）
            show_ti_yong: 是否展示体用断卦
            show_graph: 是否展示六爻卦象图
        """
        ben = self.get_gua(gua_result["ben_gua_id"])
        bian = self.get_gua(gua_result["bian_gua_id"])
        mutual = self.get_gua(gua_result["mutual_gua_id"]) if show_mutual else {}
        dong_yao = gua_result["dong_yao"]

        # 基本信息
        lines = []
        lines.append("# 🔮 云岿山卜卦")
        lines.append("")
        lines.append(f"**问题**：{question}")
        lines.append(f"**类别**：{category}")
        lines.append(f"**起卦时间**：{gua_result['timestamp']}（{gua_result['shichen_name']}时）")
        lines.append("")

        # 本卦
        lines.append(f"## 本卦：{ben.get('name', '')} {ben.get('symbol', '')}")
        lines.append(f"> {ben.get('judgment', '')}")
        lines.append("")
        lines.append(f"**白话**：{ben.get('judgment_plain', '')}")
        lines.append("")
        lines.append(f"**象**：{ben.get('image', '')}")
        lines.append("")

        # 六爻（完整或仅动爻）
        ben_lines = ben.get("lines", [])
        if show_graph:
            lines.append("### 卦象图")
            lines.append(build_gua_graph(lines_of(gua_result["ben_gua_id"]), [dong_yao], ben_lines))
            lines.append("")

        if show_full_lines and ben_lines:
            lines.append("### 六爻")
            for i, line_info in enumerate(ben_lines, 1):
                marker = " ◀ 动爻" if i == dong_yao else ""
                lines.append(f"- {line_info['text']}")
                lines.append(f"  *{line_info['plain']}*{marker}")
            lines.append("")
        else:
            # 仅展示动爻
            if ben_lines and 1 <= dong_yao <= len(ben_lines):
                line_info = ben_lines[dong_yao - 1]
                lines.append(f"## 动爻：第{dong_yao}爻")
                lines.append(f"> {line_info['text']}")
                lines.append("")
                lines.append(f"**白话**：{line_info['plain']}")
                lines.append("")

        # 互卦（过程）
        if mutual:
            lines.append(f"## 互卦：{mutual.get('name', '')} {mutual.get('symbol', '')}（过程）")
            lines.append(f"> {mutual.get('judgment', '')}")
            lines.append("")
            lines.append(f"**白话**：{mutual.get('judgment_plain', '')}")
            lines.append("")

        # 变卦
        lines.append(f"## 变卦：{bian.get('name', '')} {bian.get('symbol', '')}（结局）")
        if show_changing_detail:
            lines.append(f"> {bian.get('judgment', '')}")
            lines.append("")
            lines.append(f"**白话**：{bian.get('judgment_plain', '')}")
        lines.append("")

        # 体用断卦
        if show_ti_yong:
            ty = self.analyze_ti_yong(gua_result)
            if ty:
                lines.append(format_ti_yong_section(ty))

        # 分类指引
        cat_label = category if category != "综合" else "综合"
        lines.append(f"## 📌 {cat_label}指引")
        categories = ben.get("categories", {})
        if category != "综合" and category in categories:
            lines.append(categories[category])
        else:
            # 综合类：输出所有分类
            for cat_name, cat_text in categories.items():
                lines.append(f"- **{cat_name}**：{cat_text}")
        lines.append("")

        return "\n".join(lines)

    def build_gua_detail(self, gid: str, info: dict) -> str:
        """构建单卦详细资料的 Markdown"""
        lines = []
        lines.append(f"## {info.get('name', '')} {info.get('symbol', '')}")
        lines.append(f"**上卦**：{info.get('upper', '')}  **下卦**：{info.get('lower', '')}")
        lines.append("")
        lines.append(f"> {info.get('judgment', '')}")
        lines.append("")
        lines.append(f"**白话**：{info.get('judgment_plain', '')}")
        lines.append("")
        lines.append(f"**象**：{info.get('image', '')}")
        lines.append("")

        # 六爻
        ben_lines = info.get("lines", [])
        if ben_lines:
            lines.append("### 六爻")
            for line_info in ben_lines:
                lines.append(f"- {line_info['text']}")
                lines.append(f"  *{line_info['plain']}*")
            lines.append("")

        # 分类
        categories = info.get("categories", {})
        if categories:
            lines.append("### 分类指引")
            for cat_name, cat_text in categories.items():
                lines.append(f"- **{cat_name}**：{cat_text}")
            lines.append("")

        return "\n".join(lines)

    def _build_gua_info_dict(self, gua_result: dict) -> dict:
        """将起卦结果和卦数据合并为一个方便 LLM 使用的字典"""
        ben = self.get_gua(gua_result["ben_gua_id"])
        bian = self.get_gua(gua_result["bian_gua_id"])
        dong_yao = gua_result["dong_yao"]

        ben_lines = ben.get("lines", [])
        line_text = ""
        line_plain = ""
        if ben_lines and 1 <= dong_yao <= len(ben_lines):
            line_data = ben_lines[dong_yao - 1]
            line_text = line_data["text"]
            line_plain = line_data["plain"]

        return {
            "ben_name": ben.get("name", ""),
            "ben_judgment": ben.get("judgment", ""),
            "ben_judgment_plain": ben.get("judgment_plain", ""),
            "bian_name": bian.get("name", ""),
            "bian_judgment": bian.get("judgment", ""),
            "dong_yao": dong_yao,
            "line_text": line_text,
            "line_plain": line_plain,
        }

    async def llm_interpret(
        self,
        context,
        event,
        gua_result: dict,
        question: str,
        category: str,
        temperature: float = 0.7,
        max_tokens: int = 400,
    ) -> str:
        """
        调用 AstrBot 内置 LLM 进行智能解卦。
        尝试新 API (v4.5.7+)，失败时回退旧 API，最终静默返回空字符串。
        """
        try:
            gua_info = self._build_gua_info_dict(gua_result)
            ty = self.analyze_ti_yong(gua_result)

            ty_block = ""
            if ty:
                ty_block = (
                    f"【体用】体卦{ty['ti']}（{ty['ti_wuxing']}，月令{ty['ti_state']}）"
                    f" vs 用卦{ty['yong']}（{ty['yong_wuxing']}，月令{ty['yong_state']}）"
                    f" → {ty['relation']}，吉凶倾向：{ty['level']}\n"
                    f"【变卦用卦】{ty.get('bian_yong', '')}"
                    f"（{ty.get('bian_relation', '')}）\n"
                )

            prompt = f"""你是一位精通周易的解卦师。请用通俗白话为用户解读卦象。

【用户问题】{question}
【问题类别】{category}

【本卦】{gua_info['ben_name']}
卦辞：{gua_info['ben_judgment']}
白话：{gua_info['ben_judgment_plain']}

【动爻】第{gua_info['dong_yao']}爻
{gua_info['line_text']}（{gua_info['line_plain']}）

【变卦】{gua_info['bian_name']}
卦辞：{gua_info['bian_judgment']}

{ty_block}
请按以下要求输出：
1. 紧扣用户问题，给出贴合实际的分析（约 100-150 字）
2. 用体用生克与月令旺衰来说明「为什么」，但要用日常生活语言，不堆砌术语
3. 结尾给出 1-2 句中肯的行动建议
4. 避免迷信用语，以人生哲理风格为主；不做绝对化的命运断言
5. 不要重复上面已有的卦辞原文
"""
            # 尝试新 API (v4.5.7+)
            try:
                umo = event.unified_msg_origin if event else None
                provider_id = await context.get_current_chat_provider_id(umo=umo) if umo else None
                if provider_id:
                    kwargs = {"chat_provider_id": provider_id, "prompt": prompt}
                    if temperature:
                        kwargs["temperature"] = temperature
                    if max_tokens:
                        kwargs["max_tokens"] = max_tokens
                    llm_resp = await context.llm_generate(**kwargs)
                    return llm_resp.completion_text or ""
            except Exception:
                pass

            # 回退旧 API
            provider = await context.get_using_provider_async()
            if provider is None:
                return ""
            response = await provider.text_chat(
                prompt=prompt,
                session_id=None,
                contexts=[],
            )
            return response.completion_text or ""
        except Exception:
            return ""
