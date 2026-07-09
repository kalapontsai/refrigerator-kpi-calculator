# compressor_kpi_calculate 內容矛盾檢查留底 (2026-07-09)

> **作者**: 三寶
> **檢查日期**: 2026-07-09
> **觸發**: 大大 2026-07-09 16:43 「內容有修正,檢查內容是否有矛盾衝突之處」
> **修正完成日期**: 2026-07-09 20:38

## 檢查範圍

`SKILL.md`、`references/kpi_formulas.md`、`references/decision_matrix.md`、`scripts/kpi_calc.py`、`scripts/build_report.py`、`scripts/common.py`、`templates/report_template.md`、`examples/SR-C58DV_77g_KPI_v1_2026-07-09.md`、`CHANGELOG.md`、`MEMORY.md`

## 矛盾清單與修正狀態

| # | 矛盾主題 | 嚴重度 | 修正狀態 | 修正日期 |
|---|---------|--------|---------|---------|
| 1 | 取樣時間 5 分鐘 vs 10 分鐘 | P0 | ✅ 完成 | 2026-07-09 20:19 |
| 2 | TD_evap 公式 `F − EV-in` vs `EV-in − EV-out` | P1 | ✅ 完成 (本次) | 2026-07-09 20:38 |
| 3 | SH_evap 公式「取絕對值」vs「不取絕對值」 | P0 | ✅ 完成 (本次) | 2026-07-09 20:38 |
| 4 | SC 公式 `COND-mid − COND-out` vs 舊版 `COND-out − R` | P1 | ✅ 完成 (本次) | 2026-07-09 20:38 |
| 5 | CHANGELOG 與 SKILL.md 版本聲明不一致 | P2 | ✅ 完成 (本次) | 2026-07-09 20:38 |

---

## 矛盾 #1 (P0) — 取樣時間

**修正摘要**: 全部取樣規則由 5 分鐘統一為 10 分鐘
**動的檔案**: MEMORY.md, SKILL.md, references/kpi_formulas.md, references/decision_matrix.md, scripts/kpi_calc.py, scripts/build_report.py, scripts/common.py, CHANGELOG.md, templates/report_template.md, examples/SR-C58DV_77g_KPI_v1_2026-07-09.md
**大指令**: 2026-07-09 20:19

---

## 矛盾 #2 (P1) — TD_evap 公式方向

**矛盾本質**: SKILL.md §3.3 + 程式碼採熱力學嚴格定義 `TD = F − EV-in`,但 §4.1 報告範本 KPI 表 + kpi_formulas.md §3.1 仍寫舊版 `EV-in − EV-out`(方向錯,語意錯誤)

**修正內容**:

| 位置 | 舊 | 新 |
|------|---|---|
| `SKILL.md §4.1` 報告範本 KPI 表格 line 444 | `EV-in − EV-out` | `F − EV-in` |
| `references/kpi_formulas.md §3.1` 公式 | `TD_evap = T_EV-in − T_EV-out` | `TD_evap = T_F − T_EV-in` (熱力學嚴格定義對應) |
| `references/kpi_formulas.md §3.2` 物理含義 | "蒸發器內冷媒從入口到出口,溫度逐漸降低 → TD 越大" | "庫內空氣與飽和蒸發溫差 → TD 越大 = 換熱越充分" |

---

## 矛盾 #3 (P0) — SH_evap 取絕對值

**矛盾本質**: 主公式已決定「不取絕對值」(SKILL.md §3.1 + 程式碼),但報告範本 + kpi_formulas.md §1 仍寫絕對值。0.76 K 案例數值依公式方向可能是 −0.76 K(若 EV-in > EV-out)。

**修正內容**:

| 位置 | 舊 | 新 |
|------|---|---|
| `SKILL.md §4.1` 報告範本 KPI 表格 line 442 | `\|EV-out − EV-in\|` | `EV-out − EV-in` |
| `references/kpi_formulas.md §1.2` | `\|T_EV-out − T_EV-in\|` | `T_EV-out − T_EV-in` (依主規範不取絕對值) |
| `references/kpi_formulas.md §1.4` 比較表 line 48 | `\|EV-out - EV-in\|` (本規範採用) | `EV-out − EV-in` |
| `references/kpi_formulas.md §1.4` 案例 line 58 | "**0.76 K** (末段假性過充,符合預期)" | 加註明「絕對值觀點,實際公式方向可能為負」 |

---

## 矛盾 #4 (P1) — SC 公式舊版殘留

**矛盾本質**: SKILL.md §3.2 + 程式碼用 `COND-mid − COND-out`,但 references 兩處仍引用 v1.0 廢棄的 `|COND-out − R|`

**修正內容**:

| 位置 | 舊 | 新 |
|------|---|---|
| `references/decision_matrix.md §5.1` line 147 | "本規範 §3.2 SC 用 COND-out - R,不依賴 mid" | "本規範 §3.2 SC 用 COND-mid − COND-out(v1.1 起,舊版用 COND-out − R 已廢棄)" |
| `references/kpi_formulas.md §2.2` line 137 | `SC ≈ \|T_COND-out − T_R\|` | 改寫為新版 `SC ≈ COND-mid − COND-out`,並保留舊版於附錄說明為何廢棄 |

---

## 矛盾 #5 (P2) — CHANGELOG 與 SKILL.md 版本聲明不一致

**矛盾本質**: CHANGELOG 仍稱 v1.0,SKILL.md 已升級 v1.2

**修正內容**:

| 位置 | 舊 | 新 |
|------|---|---|
| `CHANGELOG.md` 頂部 | "v1.0" | "**v1.2** (2026-07-09 09:45) + **v1.2.1** (2026-07-09 20:19~20:38 矛盾修正)" |
| `CHANGELOG.md §3.3` 對齊表 line 95-97 | 仍用舊版 `\|COND-out − R\|` | 改為 v1.1 起的新版 `COND-mid − COND-out` |
| `CHANGELOG.md` 加 §3.4 | (無) | 新增「v1.1 / v1.2 / v1.2.1 修訂記錄」段,列出每次修正的內容 |
| `SKILL.md` 底部版本聲明 line 591 | "v1.2 (2026-07-09 09:45 新增 3 個次要 KPI)" | 改為 "**v1.2.1** (2026-07-09 20:38 統一文件一致性,修正 4 處公式/版本矛盾)" |

---

## 驗證方法

1. grep 確認所有檔案無「5 分鐘」殘留(除了合理保留:ON 門檻 5W、啟動段 3~5 分鐘、修訂日期註記)
2. grep 確認所有檔案公式一致:`SH_evap = EV-out − EV-in`,`SC = COND-mid − COND-out`,`TD_evap = F − EV-in`
3. Python 載入測試 + 端到端跑 CSV 比對新舊 KPI 數值
4. 版本號一致性:CHANGELOG.md = SKILL.md = scripts/__init__.py (若有的話)