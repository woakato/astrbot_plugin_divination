"""
卦历：本地保存每个用户的起卦记录，支持回看。

存储位置：插件目录下 data/history.json
结构：{ "<user_id>": [ {ts, method, question, ben, bian, dong, level}, ... ] }
每用户默认保留最近 30 条，文件整体上限 2000 条，超限按时间淘汰。
"""

import json
import os
import time
from pathlib import Path
from typing import Dict, List

MAX_PER_USER = 30
MAX_TOTAL = 2000


class History:
    """轻量 JSON 卦历存储（同步读写，体积小、无需额外依赖）"""

    def __init__(self, path: Path = None):
        if path is None:
            path = Path(__file__).parent / "data" / "history.json"
        self.path = Path(path)
        self._data: Dict[str, List[dict]] = {}
        self._load()

    def _load(self):
        try:
            if self.path.exists():
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self._data = data
        except (OSError, json.JSONDecodeError):
            self._data = {}

    def _save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            # 存储失败不应影响正常起卦
            pass

    def add(self, user_id: str, record: dict) -> None:
        """追加一条卦历记录"""
        if not user_id:
            return
        rec = dict(record)
        rec.setdefault("ts", time.strftime("%Y-%m-%d %H:%M"))
        # 精简字段，避免历史文件膨胀
        keep = {"ts", "method", "question", "ben", "bian", "dong", "level"}
        rec = {k: v for k, v in rec.items() if k in keep}
        items = self._data.setdefault(str(user_id), [])
        items.append(rec)
        if len(items) > MAX_PER_USER:
            del items[:-MAX_PER_USER]
        self._trim_total()
        self._save()

    def _trim_total(self):
        total = sum(len(v) for v in self._data.values())
        if total <= MAX_TOTAL:
            return
        # 统一按时间戳升序淘汰最旧的记录
        flat = []
        for uid, items in self._data.items():
            for i, it in enumerate(items):
                flat.append((it.get("ts", ""), uid, i))
        flat.sort()
        drop = total - MAX_TOTAL
        for _, uid, _ in flat[:drop]:
            if self._data.get(uid):
                self._data[uid].pop(0)

    def recent(self, user_id: str, limit: int = 8) -> List[dict]:
        """取某用户最近 limit 条记录（新的在前）"""
        items = self._data.get(str(user_id), [])
        return list(reversed(items[-limit:]))
