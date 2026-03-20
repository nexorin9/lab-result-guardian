# Lab Result Guardian - 检验结果守护者

## 项目简介

**Lab Result Guardian**（检验结果守护者）是一个用于监控检验结果状态的状态机系统。主要功能包括：

- **状态机管理**：跟踪检验结果从发布到解决的完整生命周期
- **遗弃检测**：自动检测超过超时阈值的未确认检验结果
- **升级链**：根据紧急程度自动触发升级流程（护士 → 住院医师 → 主治医师 → 科室主任）
- **LLM 救援报告**：使用大语言模型生成易读的救援报告，帮助快速处理遗弃的检验结果

## 核心概念

### 检验结果状态

| 状态 | 说明 |
|------|------|
| PUBLISHED | 结果已发布，等待确认 |
| ACKNOWLEDGED | 结果已确认 |
| ACTIONED | 已采取行动 |
| RESOLVED | 已解决 |
| ESCALATED | 已升级 |

### 紧急程度与超时阈值

| 紧急程度 | 超时阈值 |
|----------|----------|
| CRITICAL | 15 分钟 |
| HIGH | 30 分钟 |
| MEDIUM | 60 分钟 |
| LOW | 120 分钟 |

## 技术栈

- **Python 3.10+**
- **pandas**: 数据处理
- **click**: CLI 框架
- **rich**: 终端美化输出
- **anthropic**: LLM API 集成
- **python-dotenv**: 环境变量管理

## 安装

```bash
pip install -r requirements.txt
```

## 配置

复制 `.env.example` 为 `.env`，并填入您的 API 密钥：

```bash
cp .env.example .env
```

在 `.env` 中设置：
```
ANTHROPIC_API_KEY=your_api_key_here
```

## 使用方法

### 查看当前状态

```bash
python -m src.cli status
```

### 生成救援报告

```bash
python -m src.cli report --output rescue_report.txt
```

### 持续监控

```bash
python -m src.cli monitor --interval 60
```

### 按紧急程度筛选

```bash
python -m src.cli status --urgency-filter CRITICAL
```

### JSON 输出

```bash
python -m src.cli status --json
```

## 项目结构

```
lab-result-guardian/
├── data/                      # 数据目录
│   ├── sample_lab_results.csv # 示例检验数据
│   └── escalation_config.json  # 升级配置
├── templates/                 # 模板目录
├── src/                       # 源代码
│   ├── __init__.py
│   ├── cli.py                 # CLI 接口
│   ├── config.py              # 配置管理
│   ├── models.py              # 数据模型
│   ├── state_machine.py       # 状态机
│   ├── escalation.py           # 升级链
│   └── llm_reports.py         # LLM 报告生成
├── templates/                 # 模板目录
├── buymeacoffee.png           # 打赏图片
├── .gitignore
├── requirements.txt
└── README.md
```

## 数据格式

### 检验结果 CSV

| 字段 | 说明 |
|------|------|
| id | 检验结果唯一标识 |
| patient_id | 患者 ID |
| test_name | 检验项目名称 |
| value | 检验数值 |
| unit | 单位 |
| ref_low | 参考值下限 |
| ref_high | 参考值上限 |
| urgency_level | 紧急程度 |
| ordering_provider | 开单医生 |
| responsible_provider | 负责医生 |
| status | 当前状态 |
| published_at | 发布时间 |
| acknowledged_at | 确认时间 |
| actioned_at | 行动时间 |

### 升级配置 JSON

```json
{
  "default_chain": ["nurse", "resident", "attending", "department_head"],
  "departments": {
    "internal_medicine": { ... },
    "surgery": { ... },
    "emergency": { ... },
    "icu": { ... }
  }
}
```

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
