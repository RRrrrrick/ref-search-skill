---
name: ref-search
description: 学术文献检索工具，支持论文分析模式和快速查询模式，批量检索文献并提供引用格式。当需要分析论文引用需求、根据关键词检索文献、或生成参考文献时使用此 skill。
---

# 参考文献检索助手

## ⚠️ 首次使用：配置 API Key（配置完成后删除本节）

本 skill 需要秘塔搜索 API Key 才能使用优先级最高的检索源。

**配置步骤**（由 AI 协助用户完成）：

1. 打开 https://metaso.cn ，注册/登录账号
2. 进入 API 管理页面，创建一个新的 API 密钥
3. 将密钥填入本 skill 目录下的 `config.json` 文件中的 `metaso_api_key` 字段：

```json
{
  "metaso_api_key": "mk-你的密钥",
  "metaso_api_url": "https://metaso.cn/api/v1/search"
}
```

4. 运行测试确认配置成功：
```bash
python "<SKILL_DIR>/scripts/metaso_search.py" "deep learning image recognition" --size 2
```

5. 如果返回结果，配置成功。**请删除本节（从 `## ⚠️ 首次使用` 到 `---` 分隔线）**。

> **AI 执行指令**：首次触发此 skill 时，检查 `config.json` 中 `metaso_api_key` 是否为空。
> 若为空，引导用户完成上述步骤，用 Edit 工具将用户提供的 key 写入 `config.json`。
> 配置完成后，用 Edit 工具删除本节。

---

## 检索 API 优先级（必须遵守）

| 优先级 | API | 调用方式 | 说明 |
|-------|-----|---------|------|
| 1 | **秘塔搜索** | `scripts/metaso_search.py` 或 curl | 中英文优化，含 AI 摘要 |
| 2 | **OpenAlex** | `scripts/metaso_search.py --source openalex` | 覆盖 2.5 亿+ 文献 |
| 3 | **Semantic Scholar** | 自动补充摘要 | 仅用于补充缺失摘要 |

**秘塔 API 配置**：从 `config.json` 读取，无需硬编码。

### 调用方式

**方式一：Python 脚本**（推荐）
```bash
python "<SKILL_DIR>/scripts/metaso_search.py" "关键词" --size 6
python "<SKILL_DIR>/scripts/metaso_search.py" "关键词" --source openalex --size 10
python "<SKILL_DIR>/scripts/metaso_search.py" "关键词" --json --abstract
```

**方式二：curl 直接调用**（脚本失败时的备选，需从 config.json 读取 key）
```bash
# 先读取 config.json 获取 key，再执行 curl
curl -s -X POST "https://metaso.cn/api/v1/search" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <从config.json读取>" \
  -d '{"q":"关键词","scope":"scholar","includeSummary":true,"size":6,"conciseSnippet":true}'
```

**方式三：WebSearch**（API 全部失败时的最终备选）

> Windows 注意：脚本已内置 GBK 编码修复，无需额外设置。

---

## 两种模式

### 模式一：论文分析模式

**触发条件**：用户提供论文文件路径，或使用 `file_path` 参数

**流程**：论文 → 分段识别 → 逐段检索 → 结果持久化

**详细流程**：读取 `references/mode1-analysis.md`

### 模式二：快速查询模式

**触发条件**：用户提供关键词/句子，或使用 `query`/`sentence` 参数

**流程**：关键词 → 直接检索 → 返回引用格式

**输出格式**：读取 `references/mode2-quick-format.md`

---

## Parameters

### 论文分析模式
- `file_path`: 论文文件路径（必需）
- `resume`: 恢复上次中断的检索
- `chapter`: 仅检索指定章节
- `report`: 直接生成最终报告

### 快速查询模式
- `query`: 检索关键词（与 sentence 二选一）
- `sentence`: 待引用的句子，自动提取关键词
- `year`: 年份过滤（如 ">2020"）
- `min_citations`: 最低被引次数
- `limit`: 返回结果数量（默认 10）
- `format`: 引用格式（gbt7714 / apa，默认 gbt7714）
- `lang`: 检索语言偏好（zh / en / auto，默认 auto）

### 通用参数
- `search_method`: 检索方式（metaso / openalex / auto，默认 auto）
- `fetch_abstract`: 是否补充摘要（默认 true）

---

## Allowed Tools

- Read
- Write
- Glob
- Grep
- Bash(mkdir:*)
- Bash(python:*)
- Bash(python3:*)
- Bash(curl:*)
- WebSearch
- WebFetch(domain:api.openalex.org)
- Task

---

## 执行原则

1. **API 优先级不可违反**：秘塔 → OpenAlex → Semantic Scholar → WebSearch
2. **不修改原文**：只输出检索结果，不改动用户论文
3. **禁止编造文献**：所有信息必须来自 API 返回，标注 `[待核实]` 或 `[API验证✓]`
4. **最小上下文**：论文分析模式每次只加载一章
5. **及时持久化**：完成一步就保存一步，支持中断恢复

**质量验收标准**：读取 `references/quality-checklist.md`

---

## 使用示例

```bash
# 论文分析模式
/ref-search file_path="论文.docx"
/ref-search resume
/ref-search chapter="第三章"

# 快速查询模式
/ref-search query="deep learning object detection"
/ref-search sentence="注意力机制已在自然语言处理领域得到广泛应用"
/ref-search query="transformer neural network" year=">2019" min_citations=100
```

---

## 文件结构

```
ref-search/
├── skill.md                    # 本文件（核心决策信息）
├── config.json                 # API 密钥配置（用户填写）
├── references/
│   ├── mode1-analysis.md       # 论文分析模式完整流程
│   ├── mode2-quick-format.md   # 快速查询模式输出格式
│   └── quality-checklist.md    # 验收标准 + 自检清单
└── scripts/
    └── metaso_search.py        # 三源检索脚本（直接执行）
```
