"""
梅花易数 · 时间起卦法（融合问题哈希）

算法说明：
1. 获取当前时间的公历年、月、日、时辰序号
2. 对用户问题文本做哈希，提取"问题因子"（0-255），无问题时取 0
3. 上卦数 = (年 + 月 + 日 + 问题因子) % 8，若为 0 取 8
4. 下卦数 = (年 + 月 + 日 + 时辰 + 问题因子) % 8，若为 0 取 8
5. 动爻数 = (年 + 月 + 日 + 时辰 + 问题因子) % 6，若为 0 取 6

设计理念：
  传统梅花易数仅依赖时间，同一时辰内所有问题得到相同卦象。
  本算法在保留时间要素的基础上，融入问题文本的哈希值作为"问念"因子，
  使不同的人在同一时辰问不同的事能得到不同的卦象，
  同时同一人同一时辰问同一件事结果一致（保持"定数"感）。

先天八卦数对应表：
  1=乾  2=兑  3=离  4=震  5=巽  6=坎  7=艮  8=坤

卦号查询：通过 (上卦数, 下卦数) 元组查 GUA_LOOKUP 表得到 1-64 的卦号
变卦：将动爻所在卦的对应位取反（阴阳互换），重新组合查表
"""

import hashlib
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


def lines_of(gua_id: int) -> list:
    """由卦号还原六爻（1=阳 0=阴，从下到上）"""
    pair = next((k for k, v in GUA_LOOKUP.items() if v == gua_id), None)
    if not pair:
        return [0] * 6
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


def time_divination(question: str = "", user_id: str = "", now: datetime = None) -> dict:
    """
    梅花易数时间起卦（融合问题哈希与用户标识）。

    参数:
        question: 用户的问题文本，用于生成"问题因子"参与计算
        user_id: 用户唯一标识，不同用户即问同一问题也会得到不同卦象
        now: 指定时间，默认使用当前时间

    返回字典包含：
        ben_gua_id   : 本卦编号 (1-64)
        bian_gua_id  : 变卦编号 (1-64)
        dong_yao     : 动爻位置 (1-6，从下到上)
        upper_name   : 上卦名称
        lower_name   : 下卦名称
        shichen_name : 时辰名称
        timestamp    : 起卦时间字符串
    """
    if now is None:
        now = datetime.now()

    year = now.year
    month = now.month
    day = now.day
    shichen = HOUR_TO_SHICHEN[now.hour]

    # 问题因子：将用户ID + 问题文本哈希融入起卦
    # 同一时辰内，不同用户或不同问题得到不同卦象
    q_factor = _question_factor(question, user_id)

    # 计算上卦、下卦、动爻（在时间基础上叠加问题因子）
    upper = (year + month + day + q_factor) % 8 or 8
    lower = (year + month + day + shichen + q_factor) % 8 or 8
    dong_yao = (year + month + day + shichen + q_factor) % 6 or 6

    # 本卦
    ben_gua_id = GUA_LOOKUP[(upper, lower)]

    # 计算变卦：动爻位（1-6，从下到上）
    # 1-3 在下卦，4-6 在上卦
    upper_lines = list(BAGUA_LINES[upper])
    lower_lines = list(BAGUA_LINES[lower])
    if dong_yao <= 3:
        idx = dong_yao - 1
        lower_lines[idx] = 1 - lower_lines[idx]
    else:
        idx = dong_yao - 4
        upper_lines[idx] = 1 - upper_lines[idx]

    bian_upper = LINES_TO_BAGUA[tuple(upper_lines)]
    bian_lower = LINES_TO_BAGUA[tuple(lower_lines)]
    bian_gua_id = GUA_LOOKUP[(bian_upper, bian_lower)]

    # 互卦：二三四爻为下互，三四五爻为上互
    ben_lines = list(BAGUA_LINES[lower]) + list(BAGUA_LINES[upper])
    mutual_gua_id = mutual_gua(ben_lines)

    # 体用：动爻所在之卦为「用」，另一卦为「体」
    if dong_yao <= 3:
        ti_bagua, yong_bagua = BAGUA_NAMES[upper], BAGUA_NAMES[lower]
        bian_yong_bagua = BAGUA_NAMES[bian_lower]
    else:
        ti_bagua, yong_bagua = BAGUA_NAMES[lower], BAGUA_NAMES[upper]
        bian_yong_bagua = BAGUA_NAMES[bian_upper]

    return {
        "ben_gua_id": ben_gua_id,
        "bian_gua_id": bian_gua_id,
        "mutual_gua_id": mutual_gua_id,
        "dong_yao": dong_yao,
        "upper_name": BAGUA_NAMES[upper],
        "lower_name": BAGUA_NAMES[lower],
        "ti_bagua": ti_bagua,
        "yong_bagua": yong_bagua,
        "bian_yong_bagua": bian_yong_bagua,
        "month": now.month,
        "shichen_name": SHICHEN_NAMES[shichen],
        "timestamp": now.strftime("%Y-%m-%d %H:%M"),
    }


# 独立运行测试
if __name__ == "__main__":
    result = time_divination()
    print(f"起卦时间：{result['timestamp']}")
    print(f"时辰：{result['shichen_name']}时")
    print(f"上卦：{result['upper_name']}  下卦：{result['lower_name']}")
    print(f"本卦编号：{result['ben_gua_id']}")
    print(f"动爻：第 {result['dong_yao']} 爻")
    print(f"变卦编号：{result['bian_gua_id']}")
    print(f"\nGUA_LOOKUP 共 {len(GUA_LOOKUP)} 项")
