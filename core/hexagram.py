"""
梅花易数 · 起卦算法

支持三种起卦方式：
1. 时间起卦（融合问题哈希）—— 传统梅花易数时间起卦的确定性化改良
2. 数字起卦 —— 报两个/三个数字直接起卦
3. 铜钱起卦 —— 模拟三枚铜钱摇六次，可能出现多动爻或静卦

三种方式统一返回同一结构，并附带：
  - 本卦 / 变卦 / 互卦
  - 动爻（单动为 dong_yao，多动为 dong_yaos）
  - 体卦 / 用卦 / 变卦用卦

先天八卦数对应表：
  1=乾  2=兑  3=离  4=震  5=巽  6=坎  7=艮  8=坤
"""

import hashlib
import random
from datetime import datetime

# 八卦：序号 -> 名称（先天八卦数）
BAGUA_NAMES = {
    1: "乾", 2: "兑", 3: "离", 4: "震",
    5: "巽", 6: "坎", 7: "艮", 8: "坤",
}

# 八卦：序号 -> 三爻二进制（1=阳，0=阴），从下到上
BAGUA_LINES = {
    1: [1, 1, 1],  # 乾
    2: [1, 1, 0],  # 兑
    3: [1, 0, 1],  # 离
    4: [1, 0, 0],  # 震
    5: [0, 1, 1],  # 巽
    6: [0, 1, 0],  # 坎
    7: [0, 0, 1],  # 艮
    8: [0, 0, 0],  # 坤
}

# 反查：三爻元组 -> 卦号
LINES_TO_BAGUA = {tuple(v): k for k, v in BAGUA_LINES.items()}

# 64 卦查询表：(上卦号, 下卦号) -> 卦号（按周易文王序）
GUA_LOOKUP = {
    (1, 1): 1,   (8, 8): 2,   (6, 4): 3,   (7, 6): 4,
    (6, 1): 5,   (1, 6): 6,   (8, 6): 7,   (6, 8): 8,
    (5, 1): 9,   (1, 2): 10,  (8, 1): 11,  (1, 8): 12,
    (1, 3): 13,  (3, 1): 14,  (8, 7): 15,  (4, 8): 16,
    (2, 4): 17,  (7, 5): 18,  (8, 2): 19,  (5, 8): 20,
    (3, 4): 21,  (7, 3): 22,  (7, 8): 23,  (8, 4): 24,
    (1, 4): 25,  (7, 1): 26,  (7, 4): 27,  (2, 5): 28,
    (6, 6): 29,  (3, 3): 30,  (2, 7): 31,  (4, 5): 32,
    (1, 7): 33,  (4, 1): 34,  (3, 8): 35,  (8, 3): 36,
    (5, 3): 37,  (3, 2): 38,  (6, 7): 39,  (4, 6): 40,
    (7, 2): 41,  (5, 4): 42,  (2, 1): 43,  (1, 5): 44,
    (2, 8): 45,  (8, 5): 46,  (2, 6): 47,  (6, 5): 48,
    (2, 3): 49,  (3, 5): 50,  (4, 4): 51,  (7, 7): 52,
    (5, 7): 53,  (4, 2): 54,  (4, 3): 55,  (3, 7): 56,
    (5, 5): 57,  (2, 2): 58,  (5, 6): 59,  (6, 2): 60,
    (5, 2): 61,  (4, 7): 62,  (6, 3): 63,  (3, 6): 64,
}

# 时辰映射：小时 -> 时辰序号（子时=1）
HOUR_TO_SHICHEN = {
    23: 1, 0: 1,   # 子
    1: 2,  2: 2,   # 丑
    3: 3,  4: 3,   # 寅
    5: 4,  6: 4,   # 卯
    7: 5,  8: 5,   # 辰
    9: 6,  10: 6,  # 巳
    11: 7, 12: 7,  # 午
    13: 8, 14: 8,  # 未
    15: 9, 16: 9,  # 申
    17: 10, 18: 10, # 酉
    19: 11, 20: 11, # 戌
    21: 12, 22: 12, # 亥
}

SHICHEN_NAMES = [
    "", "子", "丑", "寅", "卯", "辰", "巳",
    "午", "未", "申", "酉", "戌", "亥",
]

# 爻位名称（从下到上）
YAO_POS_NAMES = ["初", "二", "三", "四", "五", "上"]


def _question_factor(question: str, user_id: str = "") -> int:
    """
    将问题文本和用户标识转化为一个 0-255 的数值因子。

    使用 MD5 哈希取首字节的值，保证：
    - 同一用户同一问题始终得到相同因子（确定性）
    - 不同用户或不同问题大概率得到不同因子（分布均匀）
    - 空问题时返回 0（兼容纯时间起卦）
    """
    if not question and not user_id:
        return 0
    seed = f"{user_id}:{question.strip()}" if question else user_id
    digest = hashlib.md5(seed.encode("utf-8")).digest()
    return digest[0]


def lines_of(gua_id: int) -> list:
    """由卦号还原六爻（1=阳 0=阴，从下到上）"""
    pair = next((k for k, v in GUA_LOOKUP.items() if v == gua_id), None)
    if not pair:
        return [0, 0, 0, 0, 0, 0]
    upper, lower = pair
    return list(BAGUA_LINES[lower]) + list(BAGUA_LINES[upper])


def gua_id_of(lines: list) -> int:
    """由六爻还原卦号"""
    lower = LINES_TO_BAGUA[tuple(lines[:3])]
    upper = LINES_TO_BAGUA[tuple(lines[3:6])]
    return GUA_LOOKUP[(upper, lower)]


def mutual_gua(lines: list) -> int:
    """
    求互卦：取本卦二三四爻为下互，三四五爻为上互。
    互卦主事情的中段过程与内里情由。
    """
    lower = [lines[1], lines[2], lines[3]]
    upper = [lines[2], lines[3], lines[4]]
    return GUA_LOOKUP[(LINES_TO_BAGUA[tuple(upper)], LINES_TO_BAGUA[tuple(lower)])]


def _bagua_pair(gua_id: int):
    """返回 (上卦名, 下卦名)"""
    pair = next((k for k, v in GUA_LOOKUP.items() if v == gua_id), None)
    if not pair:
        return "", ""
    return BAGUA_NAMES[pair[0]], BAGUA_NAMES[pair[1]]


def _ti_yong(lines: list, dong_yaos: list, bian_lines: list) -> dict:
    """
    定体用：动爻所在之卦为用，另一卦为体。

    单动爻为梅花易数通行取法；多动爻时「取动爻较多的一卦为用，平手取上卦」
    以及六爻皆静时「以上卦为体、下卦为用」是本插件的简化约定，
    并非古籍原文定法。
    返回体卦、用卦、变卦中「用」位置的新卦。
    """
    upper_lines = lines[3:6]
    lower_lines = lines[0:3]
    bian_upper_lines = bian_lines[3:6]
    bian_lower_lines = bian_lines[0:3]

    if not dong_yaos:
        # 六爻皆静：以上卦为体、下卦为用
        use_upper = True
    else:
        low_cnt = sum(1 for y in dong_yaos if y <= 3)
        up_cnt = sum(1 for y in dong_yaos if y >= 4)
        use_upper = up_cnt >= low_cnt

    if use_upper:
        ti_lines, yong_lines = lower_lines, upper_lines
        bian_yong_lines = bian_upper_lines
    else:
        ti_lines, yong_lines = upper_lines, lower_lines
        bian_yong_lines = bian_lower_lines

    return {
        "ti_bagua": BAGUA_NAMES[LINES_TO_BAGUA[tuple(ti_lines)]],
        "yong_bagua": BAGUA_NAMES[LINES_TO_BAGUA[tuple(yong_lines)]],
        "bian_yong_bagua": BAGUA_NAMES[LINES_TO_BAGUA[tuple(bian_yong_lines)]],
        "yong_pos": "upper" if use_upper else "lower",
    }


def _pack(method: str, lines: list, dong_yaos: list, now: datetime,
          question: str = "", user_id: str = "") -> dict:
    """统一打包起卦结果"""
    dong_yaos = sorted(set(dong_yaos))
    ben_id = gua_id_of(lines)

    bian_lines = list(lines)
    for y in dong_yaos:
        bian_lines[y - 1] = 1 - bian_lines[y - 1]
    bian_id = gua_id_of(bian_lines)

    upper_name, lower_name = _bagua_pair(ben_id)
    ty = _ti_yong(lines, dong_yaos, bian_lines)

    return {
        "method": method,
        "ben_gua_id": ben_id,
        "bian_gua_id": bian_id,
        "mutual_gua_id": mutual_gua(lines),
        "ben_lines": lines,
        "bian_lines": bian_lines,
        "dong_yao": dong_yaos[0] if dong_yaos else 0,
        "dong_yaos": dong_yaos,
        "upper_name": upper_name,
        "lower_name": lower_name,
        "ti_bagua": ty["ti_bagua"],
        "yong_bagua": ty["yong_bagua"],
        "bian_yong_bagua": ty["bian_yong_bagua"],
        "yong_pos": ty["yong_pos"],
        "shichen_name": SHICHEN_NAMES[HOUR_TO_SHICHEN[now.hour]],
        "timestamp": now.strftime("%Y-%m-%d %H:%M"),
        "month": now.month,
        "question": question,
        "user_id": user_id,
    }


def time_divination(question: str = "", user_id: str = "", now: datetime = None) -> dict:
    """
    梅花易数时间起卦（融合问题哈希与用户标识）。

    参数:
        question: 用户的问题文本，用于生成"问题因子"参与计算
        user_id:  用户唯一标识，不同用户即问同一问题也会得到不同卦象
        now:      指定时间，默认使用当前时间
    """
    if now is None:
        now = datetime.now()

    year, month, day = now.year, now.month, now.day
    shichen = HOUR_TO_SHICHEN[now.hour]
    q_factor = _question_factor(question, user_id)

    upper = (year + month + day + q_factor) % 8 or 8
    lower = (year + month + day + shichen + q_factor) % 8 or 8
    dong_yao = (year + month + day + shichen + q_factor) % 6 or 6

    lines = list(BAGUA_LINES[lower]) + list(BAGUA_LINES[upper])
    return _pack("time", lines, [dong_yao], now, question, user_id)


def number_divination(n1: int, n2: int, n3: int = None,
                      question: str = "", user_id: str = "", now: datetime = None) -> dict:
    """
    数字起卦（报数起卦）：
      上卦 = 第一个数 % 8（0 取 8）
      下卦 = 第二个数 % 8（0 取 8）
      动爻 = 第三个数 % 6；未给第三个数则用 (两数之和 + 时辰) % 6
    """
    if now is None:
        now = datetime.now()
    shichen = HOUR_TO_SHICHEN[now.hour]

    upper = n1 % 8 or 8
    lower = n2 % 8 or 8
    if n3 is not None:
        dong_yao = n3 % 6 or 6
    else:
        dong_yao = (n1 + n2 + shichen) % 6 or 6

    lines = list(BAGUA_LINES[lower]) + list(BAGUA_LINES[upper])
    return _pack("number", lines, [dong_yao], now, question, user_id)


def coin_divination(question: str = "", user_id: str = "",
                    now: datetime = None, rng: random.Random = None) -> dict:
    """
    铜钱起卦（金钱卦）：模拟三枚铜钱摇六次，自下而上成卦。

    每次三枚铜钱：
      三背为老阳（阳爻，动）
      两背一字为少阴（阴爻，静）
      一背两字为少阳（阳爻，静）
      三字为老阴（阴爻，动）
    """
    if now is None:
        now = datetime.now()
    if rng is None:
        rng = random.SystemRandom()

    lines = []
    dong_yaos = []
    for i in range(6):
        total = sum(rng.randint(0, 1) for _ in range(3))
        if total == 3:      # 老阳
            lines.append(1)
            dong_yaos.append(i + 1)
        elif total == 2:    # 少阴
            lines.append(0)
        elif total == 1:    # 少阳
            lines.append(1)
        else:               # 老阴
            lines.append(0)
            dong_yaos.append(i + 1)

    return _pack("coin", lines, dong_yaos, now, question, user_id)


# 独立运行测试
if __name__ == "__main__":
    r = time_divination(question="我能升职吗", user_id="10001")
    print(f"起卦时间：{r['timestamp']}  时辰：{r['shichen_name']}时")
    print(f"上卦：{r['upper_name']}  下卦：{r['lower_name']}")
    print(f"本卦：{r['ben_gua_id']}  动爻：{r['dong_yaos']}  变卦：{r['bian_gua_id']}  互卦：{r['mutual_gua_id']}")
    print(f"体：{r['ti_bagua']}  用：{r['yong_bagua']}  变用：{r['bian_yong_bagua']}")
    print(f"GUA_LOOKUP 共 {len(GUA_LOOKUP)} 项")
