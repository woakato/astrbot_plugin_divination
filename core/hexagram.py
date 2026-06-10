"""
梅花易数 · 时间起卦法

算法说明：
1. 获取当前时间的公历年、月、日、时辰序号
2. 上卦数 = (年 + 月 + 日) % 8，若为 0 取 8
3. 下卦数 = (年 + 月 + 日 + 时辰) % 8，若为 0 取 8
4. 动爻数 = (年 + 月 + 日 + 时辰) % 6，若为 0 取 6（从下往上数第几爻）

先天八卦数对应表：
  1=乾  2=兑  3=离  4=震  5=巽  6=坎  7=艮  8=坤

卦号查询：通过 (上卦数, 下卦数) 元组查 GUA_LOOKUP 表得到 1-64 的卦号
变卦：将动爻所在卦的对应位取反（阴阳互换），重新组合查表
"""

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


def time_divination(now: datetime = None) -> dict:
    """
    梅花易数时间起卦。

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

    # 计算上卦、下卦、动爻
    upper = (year + month + day) % 8 or 8
    lower = (year + month + day + shichen) % 8 or 8
    dong_yao = (year + month + day + shichen) % 6 or 6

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

    return {
        "ben_gua_id": ben_gua_id,
        "bian_gua_id": bian_gua_id,
        "dong_yao": dong_yao,
        "upper_name": BAGUA_NAMES[upper],
        "lower_name": BAGUA_NAMES[lower],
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
