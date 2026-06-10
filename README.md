# 🔮 算卦先生 · astrbot_plugin_divination

[![AstrBot](https://img.shields.io/badge/AstrBot-Plugin-blue)](https://github.com/AstrBotDevs/AstrBot)
[![Version](https://img.shields.io/badge/version-v1.2.0-green)](#)
[![License](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

> 基于**梅花易数**与**周易六十四卦**的 AstrBot 算卦插件。时间起卦，LLM 智能意图分类，自动解读，可选 LLM 智能分析。

---

## 效果预览

输入 `/算卦 我能升职吗`，输出如下 Markdown 报告：

```
# 🔮 算卦先生

**问题**：我能升职吗
**类别**：事业
**起卦时间**：2026-06-10 23:00（子时）

## 本卦：泽火革 ☱☲
> 革，己日乃孚，元亨利贞，悔亡。

**白话**：变革之卦，时机已到，诚信推动变革可得大利。

**象**：泽中有火，革。君子以治历明时。

## 动爻：第3爻
> 九三：征凶，贞厉。革言三就，有孚。

**白话**：变革多次讨论达成共识后再行动，急进有险。

## 变卦：泽雷随 ☱☳
> 随，元亨利贞，无咎。

**白话**：随顺时势，顺势而为则大吉。

## 📌 事业指引
变革创新对事业有利，但需经过充分沟通达成共识后再推进……

## 📜 智能解读
（LLM 生成的贴合问题的白话解读...）

---
*仅供娱乐参考，请理性看待。*
```

---

## 功能特性

| 特性 | 说明 |
|------|------|
| 🔮 时间起卦 | 梅花易数算法，根据公历年月日时辰自动起卦 |
| 📜 64 卦全量数据 | 卦辞、象辞、六爻爻辞、白话翻译全覆盖 |
| 🔀 本卦+变卦 | 计算动爻位置，推导变卦，展示全部变化过程 |
| 🤖 LLM 智能分类 | 调用大模型识别问题意图，精准归类到五大类别 |
| 🧠 LLM 智能解读 | 调用 AstrBot 配置的大模型，贴合问题给出白话分析（可关闭） |
| 📊 五大分类 | 事业/感情/财运/健康/出行 自动归类+定向指引 |
| 🎛️ 7 项可配置 | 在 AstrBot WebUI 面板可视化调节所有参数 |

---

## 使用指令

| 指令 | 说明 | 示例 |
|------|------|------|
| `/算卦 <问题>` | 时间起卦，输出完整解读 | `/算卦 我能升职吗` |
| `/卦象 <卦名>` | 查询单个卦的详细资料 | `/卦象 乾为天` |
| `/算卦帮助` | 显示使用帮助 | `/算卦帮助` |

---

## 配置项

在 AstrBot WebUI 管理面板 → 插件管理 → 算卦先生 中调节：

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `enable_llm_interpret` | bool | true | 启用 LLM 智能解卦 |
| `llm_temperature` | float | 0.7 | LLM 创造性 (0.0-1.5) |
| `llm_max_tokens` | int | 400 | LLM 输出最大字数 (100-2000) |
| `max_question_length` | int | 50 | 用户问题最大字符数 (10-200) |
| `show_full_lines` | bool | false | 是否展示本卦完整六爻 |
| `show_changing_gua_detail` | bool | true | 是否展示变卦详细卦辞 |
| `show_disclaimer` | bool | true | 结尾显示免责声明 |

---

## 安装

### 方法一：AstrBot WebUI 插件市场（推荐）

在 WebUI → 插件管理 中搜索 `astrbot_plugin_divination` 一键安装。

### 方法二：手动安装

```bash
cd AstrBot/data/plugins
git clone https://github.com/你的用户名/astrbot_plugin_divination.git
```

然后在 WebUI 中重启 AstrBot 或热重载插件。

---

## 起卦算法说明

采用**梅花易数·时间起卦法**：

1. 取当前公历年、月、日、时辰（子=1…亥=12）
2. **上卦数** = (年 + 月 + 日) % 8，余数 0 取 8
3. **下卦数** = (年 + 月 + 日 + 时辰) % 8，余数 0 取 8
4. **动爻数** = (年 + 月 + 日 + 时辰) % 6，余数 0 取 6
5. 通过 (上卦, 下卦) 查表得本卦编号（1-64）
6. 翻转动爻位的阴阳得变卦，重新查表

先天八卦数：1乾 2兑 3离 4震 5巽 6坎 7艮 8坤

---

## 目录结构

```
astrbot_plugin_divination/
├── main.py              # 插件入口，指令注册
├── metadata.yaml        # 插件元数据
├── _conf_schema.json    # 7 项可视化配置
├── requirements.txt     # 依赖（无外部依赖）
├── generate_gua64.py    # 64 卦数据生成脚本
├── README.md            # 本文档
│
└── core/
    ├── __init__.py       # 包标识
    ├── hexagram.py       # 梅花易数起卦算法
    ├── interpreter.py    # 解卦、分类、LLM 调用
    └── data/
        └── gua64.json   # 64 卦全量数据 (~127KB)
```

---

## 开发

### 重新生成 64 卦数据

```bash
python generate_gua64.py
```

### 测试起卦算法

```bash
python -m core.hexagram
```

---

## 免责声明

本插件仅供**文化娱乐与兴趣参考**，不构成任何现实决策依据。

- 内容基于《周易》公有领域经典，以现代白话哲理化转述
- LLM 提示词已要求"避免迷信用语，以人生哲理风格为主"
- 不涉及医疗诊断、投资建议、法律意见等高风险领域

---

## 许可

MIT License
