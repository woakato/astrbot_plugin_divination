"""
五行 · 八卦五行 · 旺相休囚死 · 体用生克

梅花易数断卦的核心不在卦辞，而在「体用」：
  - 动爻所在之卦为「用」（所占之事、外部环境），另一卦为「体」（求测者自身）
  - 体宜旺相，不宜受克；用生体为吉，体生用为泄，用克体为凶
  - 互卦看事情的中段过程，变卦看事情的最终结局

本模块只做规则计算，不包含任何随机因素，便于单独测试。

说明：体用生克、八卦五行归属、月令旺相休囚死为梅花易数的通行规则；
但用于合成「吉凶倾向」的分数权重与阈值（RELATION_SCORE / STATE_SCORE /
judge_level）是本插件自定的启发式，并非古籍原文定法，仅用于给出方向性
提示，不应视为断语。
"""

from typing import Dict, Tuple

# 八卦 -> 五行
BAGUA_WUXING = {
    "乾": "金",
    "兑": "金",
    "离": "火",
    "震": "木",
    "巽": "木",
    "坎": "水",
    "艮": "土",
    "坤": "土",
}

# 五行相生：木 -> 火 -> 土 -> 金 -> 水 -> 木
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}

# 五行相克：木 -> 土 -> 水 -> 火 -> 金 -> 木
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

# 公历月 -> 地支月令（近似节气，够用）
MONTH_ZHI = {
    1: "丑", 2: "寅", 3: "卯", 4: "辰", 5: "巳", 6: "午",
    7: "未", 8: "申", 9: "酉", 10: "戌", 11: "亥", 12: "子",
}

# 月令地支 -> 当令之五行（四季土月：辰未戌丑）
MONTH_WANG = {
    "寅": "木", "卯": "木",
    "巳": "火", "午": "火",
    "申": "金", "酉": "金",
    "亥": "水", "子": "水",
    "辰": "土", "未": "土", "戌": "土", "丑": "土",
}

# 体用关系 -> (吉凶倾向权重, 一句话说明)
RELATION_SCORE = {
    "用生体": 2.0,
    "体用比和": 1.0,
    "体克用": 0.5,
    "体生用": -1.0,
    "用克体": -2.0,
}

RELATION_DESC = {
    "用生体": "用卦生体卦，外力来助，事多顺遂，有意外之喜或贵人扶持",
    "体用比和": "体用同属一行，主客相得，诸事和顺，进展平稳",
    "体克用": "体卦克用卦，自身占优、事情可控，但需主动付出力气，成之略缓",
    "体生用": "体卦生用卦，自身向外泄气，劳心耗力、付出多于回报，宜守不宜贪",
    "用克体": "用卦克体卦，外部压力较大，易受牵制或损耗，宜谨慎退守",
}

# 旺相休囚死 -> 力量权重
STATE_SCORE = {"旺": 1.0, "相": 0.5, "休": 0.0, "囚": -0.5, "死": -1.0}

STATE_DESC = {
    "旺": "当令得时，力量最足",
    "相": "得月令相生，气势次旺",
    "休": "月令已过，力量退休息",
    "囚": "受月令所克，气机受困",
    "死": "被月令所克泄，力量最弱",
}


def bagua_wuxing(name: str) -> str:
    """八卦名 -> 五行"""
    return BAGUA_WUXING.get(name, "")


def relation_of(ti_wx: str, yong_wx: str) -> str:
    """判断体用五行关系，返回 用生体/体用比和/体克用/体生用/用克体 之一"""
    if not ti_wx or not yong_wx:
        return ""
    if ti_wx == yong_wx:
        return "体用比和"
    if SHENG.get(yong_wx) == ti_wx:
        return "用生体"
    if SHENG.get(ti_wx) == yong_wx:
        return "体生用"
    if KE.get(ti_wx) == yong_wx:
        return "体克用"
    if KE.get(yong_wx) == ti_wx:
        return "用克体"
    return ""


def month_state(wuxing: str, month: int) -> str:
    """
    返回某五行在指定公历月份下的旺衰状态：旺 / 相 / 休 / 囚 / 死

    规则（以当令五行为基准）：
      当令者旺、我生者相、生我者休、克我者囚、我克者死
    """
    zhi = MONTH_ZHI.get(month)
    if not zhi:
        return ""
    wang = MONTH_WANG.get(zhi)
    if not wang:
        return ""
    if wuxing == wang:
        return "旺"
    if SHENG.get(wang) == wuxing:
        return "相"
    if SHENG.get(wuxing) == wang:
        return "休"
    if KE.get(wuxing) == wang:
        return "囚"
    if KE.get(wang) == wuxing:
        return "死"
    return ""


def judge_level(score: float) -> Tuple[str, str]:
    """
    把体用+旺衰的合成分数映射为吉凶等级与倾向说明。

    分数区间约在 -3.0 ~ 3.0：
      >= 1.5 大吉 | >= 0.5 吉 | > -0.5 平 | > -1.5 小凶 | 其余 凶
    """
    if score >= 1.5:
        return "大吉", "时机与助力都在你这边，可放胆推进"
    if score >= 0.5:
        return "吉", "整体偏顺，按部就班即有所成"
    if score > -0.5:
        return "平", "吉凶参半，关键看自身选择与执行"
    if score > -1.5:
        return "小凶", "阻力偏多，宜放慢节奏、先稳住阵脚"
    return "凶", "外压较重，切忌硬闯，建议暂避锋芒、另寻时机"


def analyze_ti_yong(
    ti_bagua: str,
    yong_bagua: str,
    month: int,
    bian_yong_bagua: str = "",
) -> Dict:
    """
    综合分析体用关系。

    参数:
        ti_bagua:       体卦名称（如 "离"）
        yong_bagua:     用卦名称（如 "坎"）
        month:          公历月份（1-12），用于判断旺衰
        bian_yong_bagua: 变卦中用卦位置的新卦名称（可空），用于看结局

    返回:
        {
          "ti": 体卦, "yong": 用卦,
          "ti_wuxing": ..., "yong_wuxing": ...,
          "relation": 本卦体用关系,
          "relation_desc": ...,
          "ti_state": 体卦旺衰, "ti_state_desc": ...,
          "yong_state": 用卦旺衰,
          "score": 合成分数,
          "level": 吉凶等级, "level_desc": ...,
          "bian_yong": 变卦用卦, "bian_relation": 变卦体用关系,
          "bian_desc": ...
        }
    """
    ti_wx = bagua_wuxing(ti_bagua)
    yong_wx = bagua_wuxing(yong_bagua)

    rel = relation_of(ti_wx, yong_wx)
    ti_state = month_state(ti_wx, month)
    yong_state = month_state(yong_wx, month)

    score = RELATION_SCORE.get(rel, 0.0)
    # 体卦自身旺衰决定"能不能扛得住"，用卦旺衰决定"外力大不大"
    score += STATE_SCORE.get(ti_state, 0.0)
    # 用卦过旺时，体受克的凶更凶；用卦生体时，用旺则助力更强
    yong_adj = STATE_SCORE.get(yong_state, 0.0) * 0.5
    if rel in ("用克体", "体生用"):
        score += -abs(yong_adj) if yong_adj > 0 else yong_adj
    else:
        score += yong_adj

    level, level_desc = judge_level(score)

    result = {
        "ti": ti_bagua,
        "yong": yong_bagua,
        "ti_wuxing": ti_wx,
        "yong_wuxing": yong_wx,
        "relation": rel,
        "relation_desc": RELATION_DESC.get(rel, ""),
        "ti_state": ti_state,
        "ti_state_desc": STATE_DESC.get(ti_state, ""),
        "yong_state": yong_state,
        "yong_state_desc": STATE_DESC.get(yong_state, ""),
        "score": round(score, 2),
        "level": level,
        "level_desc": level_desc,
        "bian_yong": "",
        "bian_relation": "",
        "bian_desc": "",
    }

    if bian_yong_bagua:
        b_wx = bagua_wuxing(bian_yong_bagua)
        b_rel = relation_of(ti_wx, b_wx)
        result["bian_yong"] = bian_yong_bagua
        result["bian_relation"] = b_rel
        result["bian_desc"] = (
            f"变卦中用卦归于{bian_yong_bagua}（{b_wx}），与体卦成「{b_rel}」"
            f"——{RELATION_DESC.get(b_rel, '')}，此为事情的收束走向"
        )

    return result


def format_ti_yong_section(ty: Dict) -> str:
    """把 analyze_ti_yong 的结果渲染成 Markdown 片段"""
    if not ty:
        return ""
    lines = []
    lines.append("## ⚖️ 体用断卦")
    lines.append(
        f"- **体卦（你）**：{ty['ti']} · {ty['ti_wuxing']} · 月令{ty['ti_state']}"
        f"（{ty['ti_state_desc']}）"
    )
    lines.append(
        f"- **用卦（事）**：{ty['yong']} · {ty['yong_wuxing']} · 月令{ty['yong_state']}"
        f"（{ty['yong_state_desc']}）"
    )
    lines.append(f"- **体用关系**：{ty['relation']}")
    lines.append(f"  > {ty['relation_desc']}")
    lines.append(f"- **吉凶倾向**：{ty['level']} —— {ty['level_desc']}")
    if ty.get("bian_desc"):
        lines.append(f"- **变卦走势**：{ty['bian_desc']}")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    # 自检：春月（木旺）下的典型组合
    for ti, yong in [("坎", "坤"), ("离", "震"), ("乾", "离"), ("艮", "艮")]:
        r = analyze_ti_yong(ti, yong, month=3)
        print(f"{ti}({r['ti_wuxing']}) vs {yong}({r['yong_wuxing']}) -> "
              f"{r['relation']} / 体{r['ti_state']} / {r['level']} ({r['score']})")
