# {MODEL} {TITLE} 報告 (v{VERSION}, {DATE})

> **作者**: 三寶
> **資料來源**: `{CSV_PATH}`
> **分析方法**: compressor_kpi_calculate 規範 (v1.0, 2026-07-09)

---

## 一、標題 (Cover)

### 1.1 機種基本資料

| 項目 | 值 |
|------|-----|
| 機種型號 | {MODEL} |
| 容量 (總容積) | {CAPACITY} L |
| 長 × 寬 × 高 | {DIMENSIONS} mm |
| 壓縮機型號 | {COMPRESSOR} |
| 冷媒 / 充填量 | {REFRIGERANT} {CHARGE} g |
| 測試日期 | {TEST_DATE} |
| 環境溫度 | {ENV_TEMP} °C |
| 樣機編號 | {SAMPLE_ID} |

### 1.2 測試條件

- **採樣頻率**: 每 {SAMPLE_SEC} 秒/筆,共 {N_POINTS} 筆
- **測試時長**: {DURATION_MIN} 分鐘 ({DURATION_HR} 小時)
- **ON/OFF 循環**: {N_CYCLES} cycles
- **除霜段**: {N_DEFROST} 段

---

## 二、8 個溫度點統計結果

### 2.1 取值範圍

- 不含除霜段: ✓ ({N_DEFROST} 段排除)
- 穩定循環段: {N_CYCLES} cycles
- 取樣規則: ON 段末 10 分鐘 (規範 §2.3 硬規則,2026-07-09 由 5 分鐘拉長)
- 樣本數: {SAMPLE_COUNT} 點

### 2.2 統計表

| 溫度點 | 平均 (°C) | 最大 (°C) | 最小 (°C) | 標準差 (°C) |
|--------|----------|----------|----------|------------|
| F (冷凍庫) | {F_AVG} | {F_MAX} | {F_MIN} | {F_STD} |
| R (冷藏庫) | {R_AVG} | {R_MAX} | {R_MIN} | {R_STD} |
| EV-in | {EV_IN_AVG} | {EV_IN_MAX} | {EV_IN_MIN} | {EV_IN_STD} |
| EV-out | {EV_OUT_AVG} | {EV_OUT_MAX} | {EV_OUT_MIN} | {EV_OUT_STD} |
| COND-mid | {COND_MID_AVG} | {COND_MID_MAX} | {COND_MID_MIN} | {COND_MID_STD} |
| COND-out | {COND_OUT_AVG} | {COND_OUT_MAX} | {COND_OUT_MIN} | {COND_OUT_STD} |
| Dis | {DIS_AVG} | {DIS_MAX} | {DIS_MIN} | {DIS_STD} |
| Suction | {SUC_AVG} | {SUC_MAX} | {SUC_MIN} | {SUC_STD} |

---

## 三、製冷 KPI

### 3.1 計算結果

| KPI | 計算式 | 實測值 | 目標值 (甜蜜點) | 判定 |
|-----|--------|--------|----------------|------|
| SH<sub>evap</sub> | {SH_FORMULA} | {SH_VALUE} K | {SH_TARGET} | **{SH_VERDICT}** |
| SC | {SC_FORMULA} | {SC_VALUE} K | {SC_TARGET} | **{SC_VERDICT}** |
| TD<sub>evap</sub> | {TD_FORMULA} | {TD_VALUE} K | {TD_TARGET} | **{TD_VERDICT}** |

### 3.2 整體判定

**{OVERALL_VERDICT}** — 依本規範 §3.4 判定矩陣

### 3.3 多 Cycle 比較表

{CYCLE_TABLE}

### 3.4 物理意義說明

{PHYSICS_COMMENTARY}

---

## 四、分析結果

### 4.1 NotebookLM 諮詢

> **本欄位待補**: 三寶將計算結果提交 NotebookLM 53b2c193-1037-42cc-bd51-4820d98ec2eb,
> 取得完整回覆後記錄於此。

**諮詢建議問題**:

{NLM_SUGGESTED_QUESTIONS}

### 4.2 三寶自行分析

#### 結論

{CONCLUSION}

#### 行動建議

{ACTION_ITEMS}

#### 下一階段測試 (若有)

{NEXT_TEST}

---

## 五、附錄

### A. 數據檔

- `{CSV_PATH}` — 原始測試資料 ({N_POINTS} 筆)
- `csv/kpi_summary.json` — KPI 結構化結果
- `csv/kpi_by_cycle.csv` — 各 cycle KPI 明細

### B. 計算參數

| 參數 | 值 |
|------|-----|
| 壓縮機 ON 門檻 | {THRESHOLD_ON} W |
| ON 段末段取樣 | {N_MINUTES} 分鐘 |
| 排除除霜段 | ✓ |
| KPI 判定矩陣 | 規範 §3.4 |

### C. 參考來源

- 本規範: `skills/compressor_kpi_calculate/SKILL.md`
- 計算公式: `references/kpi_formulas.md`
- 判定矩陣: `references/decision_matrix.md`
- NLM 整合: `references/nlm_integration.md`
- test-analyzer (互補): `skills/test-analyzer/SKILL.md`

---

**版本**: v{VERSION} ({DATE})
**生成時間**: {GENERATED_AT}
**作者**: 三寶 (依大大 {INIT_DATE} 工作交付)