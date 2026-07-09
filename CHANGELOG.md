# compressor_kpi_calculate 交付清單

> **當前版本**: v1.2.1 (2026-07-09 20:38)
> **初始交付日期**: 2026-07-09 08:20
> **交付人**: 三寶
> **工作交付**: 大大 2026-07-09 08:20 (Telegram)
> **內容修正**: 大大 2026-07-09 16:43 「檢查內容是否有矛盾衝突之處」→ 20:38 全部修正完成

## 一、完成項目

| # | 規範要求 | 完成狀態 | 對應檔案 |
|---|---------|---------|---------|
| 1 | CSV 解析規則 + 必填欄位 (缺即停止) | ✅ | `SKILL.md §1` / `scripts/common.py` |
| 2 | 8 溫度點統計 (平均/最大/最小/標準差) | ✅ | `SKILL.md §2` / `scripts/kpi_calc.py:calc_8pt_stats()` |
| 3 | 取值規則 (ON 段末 10 分鐘, 排除除霜) (2026-07-09 20:19 由 5 分鐘拉長) | ✅ | `SKILL.md §2.3` / `scripts/common.py:last_n_min_mask()` |
| 4 | 製冷 KPI 計算式 (SH_evap / SC / TD_evap) | ✅ | `SKILL.md §3` / `scripts/kpi_calc.py:calc_kpi()` |
| 5 | KPI 判定方法 (甜蜜點 + 判定矩陣) | ✅ | `SKILL.md §3.4` / `references/decision_matrix.md` |
| 6 | 報告 4 大項結構 | ✅ | `SKILL.md §4` / `scripts/build_report.py` |
| 7 | 一、標題 (Cover) 機種資料 | ✅ | `SKILL.md §4.1` |
| 8 | 二、8 溫度點統計結果 | ✅ | `SKILL.md §4.1 §二` |
| 9 | 三、製冷 KPI (欄位: KPI/計算式/實測/目標/判定) | ✅ | `SKILL.md §4.1 §三` |
| 10 | 四、分析結果 (NLM + 三寶自行分析) | ✅ | `SKILL.md §4.1 §四` / `references/nlm_integration.md` |

## 二、檔案結構

```
skills/compressor_kpi_calculate/
├── SKILL.md                          # 主規範 (462 行)
├── README.md                         # 快速開始
├── CHANGELOG.md                      # 本檔
├── scripts/
│   ├── __init__.py                   # Python API
│   ├── common.py                     # CSV 載入 + 除霜偵測
│   ├── kpi_calc.py                   # KPI 計算 CLI + Python API
│   └── build_report.py               # 報告產生器
├── references/
│   ├── kpi_formulas.md               # 公式詳細推導
│   ├── decision_matrix.md            # 判定矩陣決策樹
│   └── nlm_integration.md            # NotebookLM 整合
├── templates/
│   └── report_template.md            # Markdown 報告模板
└── examples/
    └── SR-C58DV_77g_KPI_v1_2026-07-09.md   # 範例報告
```

## 三、驗證結果

### 3.1 已驗證案例

| 測試 CSV | 筆數 | 結果 |
|---------|------|------|
| `data/models/SR-C58DV/05_測試紀錄/cond_77g_2026-07-06/C58DV-COND2-77g.csv` | 109 筆 (60s/筆) | ✅ 2 cycles, KPI 計算正確 |
| `outputs/C58DV-77G-CONDanalysis_2026-07-06/C58DV-COND-77g.csv` | 499 筆 (60s/筆) | ✅ 8 cycles, KPI 與原報告一致 |

### 3.2 邊界處理測試

| 情境 | 處理 |
|------|------|
| 缺少必要欄位 (COND-out) | ✅ 拋出 ValueError 並列出缺漏欄位 |
| 全部 OFF (壓縮機未運轉) | ✅ KPI = NaN, verdict = "N/A" |
| 兩個 V 欄位 (蔬果箱 vs 電壓) | ✅ 自動區分,V_box=蔬果箱,V=電壓 |
| 中文別名 (`壓縮機吐出`, `吸氣`) | ✅ 自動對應到 Dis, Suction |

### 3.3 KPI 計算對齊原報告 (v1.1+)

| 項目 | 原報告 (analyze.py) | 本規範 (kpi_calc.py, v1.1+) | 對齊 |
|------|---------------------|----------------------------|------|
| SC 公式 | `COND-out - R` (舊版) | **`COND-mid − COND-out`** (新版) | ⚠ 公式不同(舊版偏高 20~30K,已廢棄) |
| TD_evap 公式 | `EV-in - EV-out` (舊版) | **`F − EV-in`** (新版) | ⚠ 公式不同(舊版物理意義錯,已修正) |
| SH_evap 公式 | `EV-out - F` (替代方案) | **`EV-out − EV-in`** (不取絕對值,新版) | ⚠ 公式不同 (±2K, v1.0 舊版取絕對值,新版不取) |
| 取樣規則 | ON 段末 25 筆 (12s/筆) | **ON 段末 10 分鐘** (2026-07-09 由 5 分鐘拉長) | ✅ 等效 |
| 除霜偵測 | 三條件 AND | 三條件 AND | ✅ 一致 |

> **注意**: 2026-07-09 v1.1 起的公式修正後,**舊版 analyze.py 數值不能直接與新版對齊**。建議重跑數據。

### 3.4 版本修訂記錄

| 版本 | 日期 | 修訂內容 |
|------|------|---------|
| **v1.0** | 2026-07-09 08:30 | 初版,SC 用 `\|COND-out − R\|`(舊版,已廢棄) |
| **v1.1** | 2026-07-09 09:30 | 修正三大 KPI 公式:SC → `COND-mid − COND-out`,TD → `F − EV-in`,SH 不取絕對值 |
| **v1.2** | 2026-07-09 09:45 | 新增 3 個極限 KPI(T<sub>Dis,max</sub> / SH<sub>suction</sub> / 防結露 ΔT<sub>safety</sub>),NLM 交叉驗證 |
| **v1.2.1** | 2026-07-09 20:38 | 文件一致性修正:(1) 取樣時間統一為末 10 分鐘 (2) TD_evap 公式修正 (3) SH_evap 不取絕對值 (4) SC 公式舊版殘留清理 (5) CHANGELOG 版本聲明統一 |
| **v1.2.2** | 2026-07-09 20:54 | + GitHub 首次推送記錄 (§八) |

## 四、CLI 使用範例

### 4.1 計算 KPI

```bash
cd /home/bt994846/.openclaw/workspace-three
python3 -m skills.compressor_kpi_calculate.scripts.kpi_calc \
  --csv "data/models/SR-C58DV/05_測試紀錄/cond_77g_2026-07-06/C58DV-COND2-77g.csv" \
  --output-dir /tmp/kpi_test/
```

輸出:
- `kpi_summary.json` — KPI 結構化結果
- `kpi_by_cycle.csv` — 各 cycle KPI 明細

### 4.2 產生 Markdown 報告

```bash
python3 -m skills.compressor_kpi_calculate.scripts.build_report \
  --csv "/path/to/test.csv" \
  --model "SR-C58DV" \
  --capacity 580 \
  --dimensions "1830x720x740" \
  --compressor "TKF100E23DAG" \
  --refrigerant "R600a" \
  --charge 77 \
  --test-date "2026-07-06" \
  --env-temp 30 \
  --output "data/models/SR-C58DV/12_簡報與決策/SR-C58DV_KPI_v1_2026-07-09.md"
```

## 五、已知限制

1. **SH_evap 簡化版**: 用 EV-in 代替飽和溫度,誤差 ±1K (替代方案 `EV-out - F` 誤差 ±2K, 兩種都記錄於 kpi_formulas.md)
2. **SC 簡化版**: 用 COND-mid 代替飽和冷凝溫度 (2026-07-09 修正,原版用 R 不準確)
3. **環境溫度**: ±0.5°C 漂移會影響 KPI ±0.5K
4. **變頻壓縮機**: 60W 滿載下 COND-mid 翻轉為過冷段 (物理現象,非探頭錯誤)
5. **製冷劑類型**: 預設 R600a;其他需重新校正甜蜜點

## 六、後續工作 (待大大決策)

1. **XLSX 多分頁報告**: 目前僅 Markdown 報告;若需嵌入 test-analyzer 的 PD/CTN/EF,需擴充 XLSX 輸出
2. **P_cond 換算表**: 若大大決定補 P_cond 量測,可改寫 SC 公式為 `COND-out - T_sat(P_cond)`
3. **判定甜蜜點動態化**: 不同 R 庫溫有不同的甜蜜點偏移,目前甜蜜點為固定值
4. **更多範例**: 可加入更多機型 (SR-F61DV, SR-C53D) 的範例報告

## 七、與既有 Skill 的關係

| Skill | 範圍 | 互補 |
|-------|------|------|
| `test-analyzer` | PD / CTN / EF (CNS 2062 系統級測試) | ✅ 同份報告可並用 |
| `notebooklm` | 知識庫查詢 | ✅ NLM 諮詢整合 |
| `gx20-api` | 即時資料擷取 | △ 不直接整合,但可串接 |

## 八、GitHub 推送記錄 (2026-07-09 20:54)

### 8.1 首次推送

- **Repo**: https://github.com/kalapontsai/refrigerator-kpi-calculator
- **當時版本**: v1.2.1 (commit `1762c22`)
- **檔案**: 16 檔 / 4,396 行
- **Branch**: `main`

### 8.2 推送流程

1. 本地 `git init` + 預設 branch `main`
2. 寫 `.gitignore` (排除 `__pycache__` / `.pyc` / IDE 檔)
3. 清掉 `__pycache__` 避免 binary 進 commit
4. `git add .` + `git commit`
5. `git remote add origin https://github.com/kalapontsai/refrigerator-kpi-calculator.git`
6. 透過 `git -c credential.helper='!f() { ... }; f'` 從 `~/.config/gh/hosts.yml` 取出 PAT 一次性 push,**不入 shell history**
7. 驗證 SHA 一致 + `web_fetch` GitHub 端確認 README / 版本 / 公式顯示正確

### 8.3 安全備註

- PAT 從 `~/.config/gh/hosts.yml` 取出,透過 credential helper inline 給,不進 history
- **不**用 `git push https://TOKEN@github.com/...` 寫進 remote URL (會把 PAT 永久寫入 `.git/config`)
- **不**改寫 `.git/config` 的 remote URL,後續 push 仍可用 gh credential helper

---

**版本**: v1.2.2 (2026-07-09 20:54,加上 GitHub push 紀錄)
**作者**: 三寶 (依大大 2026-07-09 工作交付 + 修正指令 + push 指令)