"""
生成 64 卦 JSON 数据文件
合并 __gua_part1.py 和 __gua_part2.py 的数据
"""
import json
from pathlib import Path

_here = Path(__file__).parent

GUA_DATA = {}

for _fname in ["__gua_part1.py", "__gua_part2.py"]:
    _ns = {}
    exec((_here / _fname).read_text(encoding="utf-8"), _ns)
    _key = "GUA_PART1" if "part1" in _fname else "GUA_PART2"
    GUA_DATA.update(_ns[_key])

if __name__ == "__main__":
    data_path = _here / "core" / "data" / "gua64.json"
    data_path.parent.mkdir(parents=True, exist_ok=True)
    with open(data_path, "w", encoding="utf-8") as f:
        json.dump(GUA_DATA, f, ensure_ascii=False, indent=2)
    print(f"已生成 {len(GUA_DATA)} 卦数据 -> {data_path}")
