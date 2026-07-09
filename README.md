# compressor_kpi_calculate

> **冰箱製冷性能計算規範** — 從 GX20 測試 CSV 自動產生 8 溫度點統計 + 製冷 KPI 判定 + NLM 整合報告

## 規範版本

- **v1.2.1** (2026-07-09 20:38 文件一致性修正)
- **v1.0** (2026-07-09 建立)
- **作者**: 三寶
- **決策**: 大大 2026-07-09 工作交付 + 16:43~20:38 文件修正指令

## 快速開始

### 安裝

無需額外安裝,使用既有的 pandas / numpy 環境:

```bash
cd /home/bt994846/.openclaw/workspace-three
python3 -c "import pandas, numpy; print('OK')"
```

### CLI 用法

```bash
# 1. 計算 KPI (含 JSON 與每 cycle CSV)
python3 -m skills.compressor_kpi_calculate.scripts.kpi_calc \
  --csv "/path/to/test_record.csv" \
  --output-dir outputs/kpi_YYYY-MM-DD/

# 2. 產生完整 Markdown 報告

範例:
python3 -m skills.compressor_kpi_calculate.scripts.build_report \
  --csv "/path/to/test_record.csv" \
  --model "C58DV" \
  --capacity 580 \
  --dimensions "1830x720x740" \
  --compressor "TKF100E23DAG" \
  --refrigerant "R600a" \
  --charge 78 \
  --test-date "2026-07-06" \
  --env-temp 30 \
  --output "data/models/SR-C58DV/12_簡報與決策/SR-C58DV_KPI_v1_2026-07-09.md"
```

### Python API

```python
from skills.compressor_kpi_calculate.scripts.kpi_calc import analyze

result = analyze("test_record.csv")
print(result["kpi"])           # SH_evap / SC / TD_evap
print(result["extreme_kpi"])   # T_Dis_max / SH_suction / ΔT_safety
print(result["stats_8pt"])      # 8 溫度點 × 4 統計
print(result["overall_verdict"]) # 整體判定
```

## 規範核心

### 1. CSV 解析 (§1)

- 必填 12 欄位: `datetime, F, R, EV-in, EV-out, COND-mid, COND-out, Dis, Suction, V, I, W`
- 缺一不可,缺失即停止作業並通知大大
- 自動處理別名對應 (例: `freezer` → `F`, `壓縮機吐出` → `Dis`)
- 自動處理重複 V 欄位 (蔬果箱 vs 電壓,用值範圍區分; 若有兩個 V, 前者更名為V_box)

### 2. 8 溫度點統計 (§2)

- 取樣規則: **ON 段末 10 分鐘** (硬規則)
- 排除除霜段 (三條件 AND)
- 排除 第一段與最後一段
- 至少 3 個穩定且連續的循環段, 小於3個即停止作業並通知大大
- 統計項: 平均 / 最大 / 最小 / 標準差

### 3. 製冷 KPI (§3)

| KPI | 簡化公式 | 甜蜜點 | 判定優先序 |
|-----|---------|--------|-----------|
| SH<sub>evap</sub> | EV-out − EV-in (不取絕對值) | 1~3 K | 3 |
| SC | COND-mid − COND-out | 2~3 K | 1 |
| TD<sub>evap</sub> | F − EV-in | 5~10 K | 2 |

### 4. 報告 4 大項 (§4)

- 一、標題 (Cover) — 機種資料 + 測試條件
- 二、8 溫度點統計結果
- 三、製冷 KPI (計算式 + 判定)
- 四、分析結果 (NLM 諮詢 + 三寶自行分析)

## 與 test-analyzer 的關係

| 項目 | test-analyzer | compressor_kpi_calculate |
|------|---------------|--------------------------|
| 範圍 | PD / CTN / EF 三種 CNS 2062 測試 | 製冷 KPI (8 溫度點 + SH/SC/TD) |
| 整合 | test-analyzer 處理「系統級」效能|compressor_kpi_calculate 處理「製冷循環級」KPI |
| 取值方法 | on_off 整個循環段的值全取再平均 | ON 段末 10 分鐘 (評估壓縮機啟動時的狀態) |

兩者可並用於同一份報告。

## 文件結構

```
skills/compressor_kpi_calculate/
├── SKILL.md                          # 主規範文件
├── README.md                         # 本檔
├── scripts/
│   ├── __init__.py
│   ├── common.py                     # CSV 載入、除霜偵測
│   ├── kpi_calc.py                   # KPI 計算主程式
│   └── build_report.py               # 報告產生器
├── references/
│   ├── kpi_formulas.md               # 公式詳細推導
│   ├── decision_matrix.md            # 判定矩陣決策樹
│   └── nlm_integration.md            # NotebookLM 整合方式
├── templates/
│   └── report_template.md            # Markdown 報告模板
└── examples/
    └── SR-C58DV_77g_KPI_v1_2026-07-09.md  # 範例報告
```

## 已知限制

| 項目 | 限制 |
|------|------|
| SH<sub>evap</sub> 簡化版 | 用 EV-in 代替飽和溫度,誤差 ±1K |
| SC 簡化版 | 用 COND-mid 代替飽和冷凝溫度 (更接近 P_cond 換算),不用 R |
| 環境溫度 | ±0.5°C 漂移會影響 KPI ±0.5K |
| 變頻壓縮機 | 60W 滿載下 COND-mid 翻轉為過冷段 (物理現象) |
| 製冷劑類型 | 預設 R600a;其他需重新校正甜蜜點 |

## 參考來源

- 本規範: `SKILL.md`
- 計算公式: `references/kpi_formulas.md`
- 判定矩陣: `references/decision_matrix.md`
- NLM 整合: `references/nlm_integration.md`
- 過往決策: `MEMORY.md` §冷媒充填 KPI 取樣硬規則 (2026-07-04)
- test-analyzer skill: `skills/test-analyzer/SKILL.md` (互補)
- NotebookLM 53b2c193-1037-42cc-bd51-4820d98ec2eb (冰箱製冷原理與計算)