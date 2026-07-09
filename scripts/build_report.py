"""
compressor_kpi_calculate - 報告產生器
======================================

從 KPI 分析結果 + 機種資料,產生 Markdown 報告 (4 大項結構)。

CLI:
    python3 build_report.py \
        --csv PATH \
        --model SR-XXXXXX \
        --capacity 580 \
        --dimensions "1830x720x740" \
        --compressor "TKF100E23DAG" \
        --refrigerant "R600a" \
        --charge 78 \
        --test-date "2026-07-06" \
        --output report.md
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from .kpi_calc import analyze, calc_8pt_stats, calc_kpi, calc_kpi_by_cycle


# ---------------------------------------------------------------------------
# 報告模板
# ---------------------------------------------------------------------------
REPORT_TEMPLATE = """# {model} {title} 報告 (v{version}, {date})

> **作者**: 三寶
> **資料來源**: `{csv_path}`
> **分析方法**: compressor_kpi_calculate 規範 (v1.0, 2026-07-09)

---

## 一、標題 (Cover)

### 1.1 機種基本資料

| 項目 | 值 |
|------|-----|
| 機種型號 | {model} |
| 容量 (總容積) | {capacity} L |
| 長 × 寬 × 高 | {dimensions} mm |
| 壓縮機型號 | {compressor} |
| 冷媒 / 充填量 | {refrigerant} {charge} g |
| 測試日期 | {test_date} |
| 環境溫度 | {env_temp} °C |
| 樣機編號 | {sample_id} |

### 1.2 測試條件

- **採樣頻率**: 每 {sample_seconds:.1f} 秒/筆,共 {n_points} 筆
- **測試時長**: {duration_minutes:.1f} 分鐘 ({duration_hours:.2f} 小時)
- **ON/OFF 循環**: {n_cycles} cycles
- **除霜段**: {n_defrost} 段
- **分析方法**: 依本規範 §1~§3 (末 10 分鐘硬規則,2026-07-09 由 5 分鐘拉長)

---

## 二、8 個溫度點統計結果

### 2.1 取值範圍

- 不含除霜段: {defrost_excluded} ({n_defrost} 段排除)
- 穩定循環段: {n_cycles} cycles
- 取樣規則: ON 段末 10 分鐘 (規範 §2.3 硬規則,2026-07-09 由 5 分鐘拉長)
- 樣本數: {sample_count} 點

### 2.2 統計表

| 溫度點 | 平均 (°C) | 最大 (°C) | 最小 (°C) | 標準差 (°C) |
|--------|----------|----------|----------|------------|
| F (冷凍庫) | {F_avg:.2f} | {F_max:.2f} | {F_min:.2f} | {F_std:.2f} |
| R (冷藏庫) | {R_avg:.2f} | {R_max:.2f} | {R_min:.2f} | {R_std:.2f} |
| EV-in | {EV_in_avg:.2f} | {EV_in_max:.2f} | {EV_in_min:.2f} | {EV_in_std:.2f} |
| EV-out | {EV_out_avg:.2f} | {EV_out_max:.2f} | {EV_out_min:.2f} | {EV_out_std:.2f} |
| COND-mid | {COND_mid_avg:.2f} | {COND_mid_max:.2f} | {COND_mid_min:.2f} | {COND_mid_std:.2f} |
| COND-out | {COND_out_avg:.2f} | {COND_out_max:.2f} | {COND_out_min:.2f} | {COND_out_std:.2f} |
| Dis | {Dis_avg:.2f} | {Dis_max:.2f} | {Dis_min:.2f} | {Dis_std:.2f} |
| Suction | {Suction_avg:.2f} | {Suction_max:.2f} | {Suction_min:.2f} | {Suction_std:.2f} |

---

## 三、製冷 KPI

### 3.1 甜蜜點 KPI (填充量 / 換熱狀態)

| KPI | 計算式 | 實測值 | 目標值 (甜蜜點) | 判定 |
|-----|--------|--------|----------------|------|
| SH<sub>evap</sub> | {SH_formula} | {SH_value:.3f} K | {SH_target} | **{SH_verdict}** |
| SC | {SC_formula} | {SC_value:.3f} K | {SC_target} | **{SC_verdict}** |
| TD<sub>evap</sub> | {TD_formula} | {TD_value:.3f} K | {TD_target} | **{TD_verdict}** |

### 3.2 極限 KPI (工程安全邊界, 2026-07-09 新增)

| 指標 | 計算式 | 實測值 | 極限值 | 判定 |
|------|--------|--------|--------|------|
| 極限吐出溫度 T<sub>Dis,max</sub> | {TDis_formula} | {TDis_value:.2f} °C | < 107 °C | **{TDis_verdict}** |
| 吸氣過熱度 SH<sub>suction</sub> | {SHsuc_formula} | {SHsuc_value:.2f} K | 5 ~ 30 K | **{SHsuc_verdict}** |
| 防結露安全裕度 ΔT<sub>safety</sub> | {DTS_formula} | {DTS_value:.2f} K | > 0 K | **{DTS_verdict}** |

**防結露計算參數**: 環境 {env_temp}°C / {env_rh_str} → 露點 **{t_dew:.2f}°C**

### 3.3 整體判定

**{overall_verdict}** — 依本規範 §3.4 判定矩陣

### 3.4 多 Cycle 比較表

{cycle_table}

### 3.5 物理意義說明

{physics_commentary}

---

## 四、分析結果

### 4.1 NotebookLM 諮詢

> **本欄位待補**: 三寶將計算結果提交 NotebookLM 53b2c193-1037-42cc-bd51-4820d98ec2eb,
> 取得完整回覆後記錄於此。

**諮詢建議問題**:
{nlm_suggested_questions}

### 4.2 三寶自行分析

#### 結論

{conclusion}

#### 行動建議

{action_items}

#### 下一階段測試 (若有)

{next_test}

---

## 五、附錄

### A. 數據檔

- `{csv_path}` — 原始測試資料 ({n_points} 筆)
- `csv/kpi_summary.json` — KPI 結構化結果
- `csv/kpi_by_cycle.csv` — 各 cycle KPI 明細

### B. 計算參數

| 參數 | 值 |
|------|-----|
| 壓縮機 ON 門檻 | {threshold_on} W |
| ON 段末段取樣 | {n_minutes} 分鐘 |
| 排除除霜段 | {defrost_excluded} |
| KPI 判定矩陣 | 規範 §3.4 |

### C. 參考來源

- 本規範: `skills/compressor_kpi_calculate/SKILL.md`
- 計算公式: `references/kpi_formulas.md`
- 判定矩陣: `references/decision_matrix.md`
- NLM 整合: `references/nlm_integration.md`
- test-analyzer (互補): `skills/test-analyzer/SKILL.md`

---

**版本**: v{version} ({date})
**生成時間**: {generated_at}
**作者**: 三寶 (依大大 2026-07-09 工作交付)
"""


# ---------------------------------------------------------------------------
# 報告產生
# ---------------------------------------------------------------------------
def _build_extreme_commentary(extreme: dict, env_temp: float | None, env_rh: float | None) -> str:
    """為極限 KPI 自動產生物理意義說明。

    2026-07-09 新增:
        T_Dis_max: 吐出溫度上限
        SH_suction: 吸氣過熱度
        delta_T_safety: 防結露安全裕度
    """
    lines = []
    tdis_v = extreme["T_Dis_max"]["verdict"]
    tdis_val = extreme["T_Dis_max"]["value"]
    shs_v = extreme["SH_suction"]["verdict"]
    shs_val = extreme["SH_suction"]["value"]
    dts_v = extreme["delta_T_safety"]["verdict"]
    dts_val = extreme["delta_T_safety"]["value"]
    t_dew = extreme["delta_T_safety"].get("t_dew")

    lines.append("**T<sub>Dis,max</sub> 解讀** (公式: max(Dis) 整段):")
    if "NG" in tdis_v:
        lines.append(f"- ⚠️ **極限超出**: {tdis_val:.2f}°C > 107°C")
        lines.append("- **油溫劣化風險**: 曲軸箱冷凍油可能碳化,排氣閥片損壞風險高")
        lines.append("- **處置**: 不可量產,需降冷媒充填、換壓縮機、或加冷凝散熱")
    elif "邊界" in tdis_v:
        lines.append(f"- ⚠️ 接近極限: {tdis_val:.2f}°C 在 95~107°C 邊界")
        lines.append("- 油溫安全但接近劣化臨界,高環境溫可能 NG")
        lines.append("- **處置**: 量產公差鎖嚴,需驗證高溫環境 (38°C) 性能")
    else:
        lines.append(f"- ✓ {tdis_val:.2f}°C < 95°C 安全,設計餘量足夠")

    lines.append("")
    lines.append("**SH<sub>suction</sub> 解讀** (公式: Suction − EV-in):")
    if "回熱不足" in shs_v:
        lines.append(f"- ⚠️ {shs_val:.2f}K < 5K,SLHX 回熱不足")
        lines.append("- **結露風險**: 吸氣管可能低於環境露點,需延長 SLHX 或加絕緣")
    elif "過熱過量" in shs_v:
        lines.append(f"- ⚠️ {shs_val:.2f}K > 50K,SLHX 過長")
        lines.append("- **體積效率下降**: 吸入氣體比容增大,製冷能力下降")
        lines.append("- **處置**: 縮短 SLHX 焊接長度 L 或降低總傳熱係數 Kcs")
    elif "邊界" in shs_v:
        lines.append(f"- ⚠️ {shs_val:.2f}K 在 30~50K 邊界")
        lines.append("- 體積效率變差,建議驗證不同 SLHX 長度")
    else:
        lines.append(f"- ✓ {shs_val:.2f}K 落在 5~30K 甜蜜區")
        lines.append("- SLHX 設計合理,回熱量適中")

    lines.append("")
    lines.append("**防結露 ΔT<sub>safety</sub> 解讀** (公式: Suction − T<sub>dew</sub>):")
    if dts_val is None:
        lines.append("- ⚠️ 未提供環境條件 (env_temp / env_rh),無法計算")
        lines.append("- 請提供 CNS 2062 標準工況 30°C / 85% RH 後重跑")
    elif "NG" in dts_v:
        lines.append(f"- ⚠️ **會結露**: {dts_val:.2f}K < 0,吸氣管溫度低於環境露點")
        lines.append(f"- 環境 {env_temp}°C/{env_rh}% → 露點 {t_dew:.2f}°C")
        lines.append("- **處置**: 增加 SLHX 長度 L 或優化總傳熱係數 Kcs")
    elif "邊界" in dts_v:
        lines.append(f"- ⚠️ 邊界: {dts_val:.2f}K 在 0~3K 範圍,接近結露")
        lines.append(f"- 環境 {env_temp}°C/{env_rh}% → 露點 {t_dew:.2f}°C")
        lines.append("- **處置**: 加管外絕緣 (Armaflex) 或在 SLHX 加散熱")
    else:
        lines.append(f"- ✓ {dts_val:.2f}K > 3K,安全裕度足夠")
        lines.append(f"- 環境 {env_temp}°C/{env_rh}% → 露點 {t_dew:.2f}°C")
        lines.append("- 管路乾燥,無結露風險")

    return "\n".join(lines)


def build_report(
    csv_path: str | Path,
    *,
    model: str,
    capacity: int,
    dimensions: str,
    compressor: str,
    refrigerant: str,
    charge: float,
    test_date: str,
    env_temp: float | None = None,
    env_rh: float | None = None,
    sample_id: str = "#1",
    title: str = "製冷性能 KPI 分析",
    version: str = "1",
    threshold_on: float = 5.0,
    n_minutes: float = 10.0,
    nlm_suggested_questions: list[str] | None = None,
    conclusion: str = "(待三寶填寫)",
    action_items: list[str] | None = None,
    next_test: str = "(視需要填寫)",
) -> str:
    """產生 Markdown 報告。"""
    result = analyze(
        csv_path,
        threshold_on=threshold_on,
        n_minutes=n_minutes,
        exclude_defrost=True,
        env_temp=env_temp,
        env_rh=env_rh,
    )

    stats = result["stats_8pt"]
    kpi = result["kpi"]
    extreme = result["extreme_kpi"]
    cycle_df = result["kpi_by_cycle"]
    today = datetime.now().strftime("%Y-%m-%d")
    sample_count = cycle_df["on_count"].sum() if not cycle_df.empty else 0

    # NLM 建議問題
    if nlm_suggested_questions is None:
        nlm_questions = [
            f"甜蜜點 KPI: SH_evap={kpi['SH_evap']['value']}K / SC={kpi['SC']['value']}K / TD_evap={kpi['TD_evap']['value']}K,綜合判定 {result['overall_verdict']},是否符合 R600a 甜蜜點預期?",
            f"極限 KPI: T_Dis_max={extreme['T_Dis_max']['value']}°C / SH_suction={extreme['SH_suction']['value']}K,是否需調整壓縮機或 SLHX 設計?",
            f"防結露: ΔT_safety={extreme['delta_T_safety']['value']}K (環境 {env_temp}°C/{env_rh}%, 露點 {extreme['delta_T_safety'].get('t_dew')}°C),是否需加管外絕緣?",
        ]
    else:
        nlm_questions = nlm_suggested_questions

    nlm_q_md = "\n".join(f"- {i+1}. {q}" for i, q in enumerate(nlm_questions))

    # Cycle 表
    if not cycle_df.empty:
        cycle_table_md = "| Cycle | 開始時間 | ON 段長 | SH<sub>evap</sub> (K) | SC (K) | TD<sub>evap</sub> (K) | W 平均 | Dis 平均 |\n"
        cycle_table_md += "|-------|---------|---------|----------------------|--------|----------------------|--------|---------|\n"
        for _, r in cycle_df.iterrows():
            cycle_table_md += (
                f"| {r['cycle_id']} | {r['start_time']} | {r['on_count']} 點 | "
                f"{r['SH_evap']:.3f} | {r['SC']:.3f} | {r['TD_evap']:.3f} | "
                f"{r['W_avg']:.2f} | {r['Dis_avg']:.2f} |\n"
            )
        # 平均列
        avg_row = (
            f"| **平均** | — | — | "
            f"**{cycle_df['SH_evap'].mean():.3f}** | "
            f"**{cycle_df['SC'].mean():.3f}** | "
            f"**{cycle_df['TD_evap'].mean():.3f}** | "
            f"**{cycle_df['W_avg'].mean():.2f}** | "
            f"**{cycle_df['Dis_avg'].mean():.2f}** |"
        )
        cycle_table_md += avg_row + "\n"
    else:
        cycle_table_md = "(無 cycle 資料,可能壓縮機未運轉或採樣時間過短)"

    # 物理意義說明 (依 KPI 判定自動產生)
    physics = _build_physics_commentary(kpi, stats)
    extreme_physics = _build_extreme_commentary(extreme, env_temp, env_rh)

    # 行動建議
    if action_items is None:
        action_items = _suggest_actions(kpi, result["overall_verdict"], extreme)
    action_md = "\n".join(f"{i+1}. {a}" for i, a in enumerate(action_items))

    # 填入模板
    report = REPORT_TEMPLATE.format(
        model=model,
        title=title,
        version=version,
        date=today,
        csv_path=csv_path,
        capacity=capacity,
        dimensions=dimensions,
        compressor=compressor,
        refrigerant=refrigerant,
        charge=charge,
        test_date=test_date,
        env_temp=env_temp if env_temp is not None else "未提供",
        sample_id=sample_id,
        sample_seconds=result["sample_seconds"],
        n_points=result["n_points"],
        duration_minutes=result["duration_minutes"],
        duration_hours=result["duration_minutes"] / 60.0,
        n_cycles=result["n_cycles"],
        n_defrost=len(result["defrost_segments"]),
        defrost_excluded="✓" if result["n_cycles"] > 0 else "—",
        sample_count=sample_count,
        F_avg=stats["F"]["avg"], F_max=stats["F"]["max"], F_min=stats["F"]["min"], F_std=stats["F"]["std"],
        R_avg=stats["R"]["avg"], R_max=stats["R"]["max"], R_min=stats["R"]["min"], R_std=stats["R"]["std"],
        EV_in_avg=stats["EV-in"]["avg"], EV_in_max=stats["EV-in"]["max"],
        EV_in_min=stats["EV-in"]["min"], EV_in_std=stats["EV-in"]["std"],
        EV_out_avg=stats["EV-out"]["avg"], EV_out_max=stats["EV-out"]["max"],
        EV_out_min=stats["EV-out"]["min"], EV_out_std=stats["EV-out"]["std"],
        COND_mid_avg=stats["COND-mid"]["avg"], COND_mid_max=stats["COND-mid"]["max"],
        COND_mid_min=stats["COND-mid"]["min"], COND_mid_std=stats["COND-mid"]["std"],
        COND_out_avg=stats["COND-out"]["avg"], COND_out_max=stats["COND-out"]["max"],
        COND_out_min=stats["COND-out"]["min"], COND_out_std=stats["COND-out"]["std"],
        Dis_avg=stats["Dis"]["avg"], Dis_max=stats["Dis"]["max"],
        Dis_min=stats["Dis"]["min"], Dis_std=stats["Dis"]["std"],
        Suction_avg=stats["Suction"]["avg"], Suction_max=stats["Suction"]["max"],
        Suction_min=stats["Suction"]["min"], Suction_std=stats["Suction"]["std"],
        SH_value=kpi["SH_evap"]["value"], SH_target=kpi["SH_evap"]["target"],
        SH_verdict=kpi["SH_evap"]["verdict"], SH_formula=kpi["SH_evap"]["formula"],
        SC_value=kpi["SC"]["value"], SC_target=kpi["SC"]["target"],
        SC_verdict=kpi["SC"]["verdict"], SC_formula=kpi["SC"]["formula"],
        TD_value=kpi["TD_evap"]["value"], TD_target=kpi["TD_evap"]["target"],
        TD_verdict=kpi["TD_evap"]["verdict"], TD_formula=kpi["TD_evap"]["formula"],
        # 極限 KPI
        TDis_value=extreme["T_Dis_max"]["value"], TDis_verdict=extreme["T_Dis_max"]["verdict"],
        TDis_formula=extreme["T_Dis_max"]["formula"],
        SHsuc_value=extreme["SH_suction"]["value"] if extreme["SH_suction"]["value"] is not None else 0.0,
        SHsuc_verdict=extreme["SH_suction"]["verdict"], SHsuc_formula=extreme["SH_suction"]["formula"],
        DTS_value=extreme["delta_T_safety"]["value"] if extreme["delta_T_safety"]["value"] is not None else 0.0,
        DTS_verdict=extreme["delta_T_safety"]["verdict"], DTS_formula=extreme["delta_T_safety"]["formula"],
        t_dew=extreme["delta_T_safety"].get("t_dew") or 0.0,
        env_rh=f"{env_rh}" if env_rh is not None else "未提供",
        env_rh_str=f"{env_rh}%" if env_rh is not None else "未提供",
        overall_verdict=result["overall_verdict"],
        cycle_table=cycle_table_md,
        physics_commentary=physics + "\n\n---\n\n" + extreme_physics,
        nlm_suggested_questions=nlm_q_md,
        conclusion=conclusion,
        action_items=action_md,
        next_test=next_test,
        threshold_on=threshold_on,
        n_minutes=n_minutes,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )

    return report


def _build_physics_commentary(kpi: dict, stats: dict) -> str:
    """依 KPI 判定自動產生物理意義說明。

    2026-07-09 修正:
        SH_evap 公式 = EV-out − EV-in
        SC      公式 = COND-mid − COND-out
        TD_evap 公式 = F − EV-in
    """
    lines = []
    sh_v = kpi["SH_evap"]["verdict"]
    sc_v = kpi["SC"]["verdict"]
    td_v = kpi["TD_evap"]["verdict"]
    sh_val = kpi["SH_evap"]["value"]
    sc_val = kpi["SC"]["value"]
    td_val = kpi["TD_evap"]["value"]

    lines.append("**SH<sub>evap</sub> 解讀** (公式: EV-out − EV-in):")
    if sh_v == "OK":
        lines.append(f"- 實測 {sh_val:.2f} K 落在甜蜜點 (1~3K) 內")
        lines.append("- 蒸發器兩相區完整,冷媒利用率佳")
    elif sh_v == "過熱段過長":
        lines.append(f"- 實測 {sh_val:.2f} K > 3K,蒸發器過熱段過長")
        lines.append("- 可能原因:充填量不足 / 蒸發器設計過大")
    elif sh_v == "過充":
        lines.append(f"- 實測 {sh_val:.2f} K 在 (1K, 3K) 間邊界,可能為過充傾向")
        lines.append("- 建議:驗證 ON 段啟動後 3~5 分鐘瞬態 SH (啟動段觀察,與末 10 分鐘取樣無關)")
    elif "末段假性過充" in sh_v:
        lines.append(f"- 實測 {sh_val:.2f} K < 0.5K,末段 SH 趨近 0")
        lines.append("- ⚠ 末段穩態特徵,不是真實過充")
        lines.append("- 建議看 ON 段全程平均或啟動段 (3~5 min) 以判定")
    elif "異常" in sh_v:
        lines.append(f"- ⚠ {sh_v}")
        lines.append("- 公式 = EV-out − EV-in 理論上為正值,負值代表數據/探頭異常")

    lines.append("")
    lines.append("**SC 解讀** (公式: COND-mid − COND-out):")
    if sc_v == "OK":
        lines.append(f"- 實測 {sc_val:.2f} K 落在甜蜜點 (2~3K) 內")
        lines.append("- 冷凝器中段兩相區為飽和狀態,出口已過冷至適當溫度")
        lines.append("- 毛細管入口穩定,COP 達標")
    elif sc_v == "過冷過量":
        lines.append(f"- 實測 {sc_val:.2f} K > 3K,冷凝過冷過量")
        lines.append("- 可能原因:充填量過多 / 冷凝器設計偏小")
        lines.append("- 風險:液態冷媒積存,啟動瞬間可能液擊")
    elif sc_v == "不足":
        lines.append(f"- 實測 {sc_val:.2f} K < 2K,冷凝過冷不足")
        lines.append("- 可能原因:充填量不足 / 冷凝器設計過大")
        lines.append("- 風險:毛細管入口可能有閃發氣體,流量不穩")
    elif "異常" in sc_v:
        lines.append(f"- ⚠ {sc_v}")
        lines.append("- 公式 = COND-mid − COND-out 理論上為正值,負值代表高功率下兩相區被「吹」延伸到 mid 之後 (參考 SKILL.md §7.1)")
        lines.append("- 建議:看 46~48W 低功率穩態段的 SC")

    lines.append("")
    lines.append("**TD<sub>evap</sub> 解讀** (公式: F − EV-in):")
    if td_v == "OK":
        lines.append(f"- 實測 {td_val:.2f} K 落在甜蜜點 (5~10K) 內")
        lines.append("- 庫內回風與蒸發飽和溫差適中,蒸發器利用率佳")
    elif td_v == "低溫差":
        lines.append(f"- 實測 {td_val:.2f} K < 5K,低溫差設計")
        lines.append("- 可能原因:蒸發器設計較保守 / 換熱面積偏大")
        lines.append("- 含意:可**減緩鰭片結霜速度**,縮小庫內溫度分佈不均")
    elif td_v == "高溫差":
        lines.append(f"- 實測 {td_val:.2f} K > 10K,蒸發器高溫差")
        lines.append("- 可能原因:蒸發器面積不足 / 風量不足 / 冷媒分配不均")
        lines.append("- 風險:設計瓶頸,需重新檢視蒸發器規格")
    elif "異常" in td_v:
        lines.append(f"- ⚠ {td_v}")
        lines.append("- 公式 = F − EV-in 理論上為正值,負值代表 EV-in > F 異常")

    return "\n".join(lines)


def _suggest_actions(kpi: dict, overall_verdict: str, extreme: dict | None = None) -> list[str]:
    """依整體判定給出行動建議。

    2026-07-09 更新: 加入極限 KPI 行動建議 (T_Dis_max / SH_suction / 防結露)。
    """
    actions = []
    if extreme:
        # 極限 KPI 優先級高 (安全邊界)
        tdis_v = extreme["T_Dis_max"]["verdict"]
        shs_v = extreme["SH_suction"]["verdict"]
        dts_v = extreme["delta_T_safety"]["verdict"]

        if "NG" in tdis_v:
            actions.append("⚠️ **T_Dis_max 超過 107°C,不可量產!** 需降冷媒充填、換壓縮機、或加冷凝散熱")
        elif "邊界" in tdis_v:
            actions.append("⚠️ T_Dis_max 接近極限 (95~107°C),驗證高溫 38°C 環境並銷量產公差鎖嚴")

        if "NG" in dts_v:
            actions.append("⚠️ **防結露 NG** (會結露),需增加 SLHX 長度或加管外絕緣")
        elif "邊界" in dts_v:
            actions.append("⚠️ 防結露接近邊界 (0~3K),建議加管外絕緣 (Armaflex)")

        if "過熱過量" in shs_v:
            actions.append("⚠️ SH_suction 過熱過量 (>50K),SLHX 過長,需縮短長度 L 或降總傳熱係數 Kcs")
        elif "回熱不足" in shs_v:
            actions.append("⚠️ SH_suction 回熱不足 (<5K),SLHX 過短或接觸熱阻過大,需增加焊接長度")

    if "系統性欠充" in overall_verdict:
        actions.append("冷媒充填量不足,建議 +2g 重新驗證")
        actions.append("同步檢查蒸發器與冷凝器設計,確認是否匹配冷媒量")
    elif "系統性過充" in overall_verdict:
        actions.append("冷媒充填量過多,建議 -2g 重新驗證")
        actions.append("注意啟動瞬間液擊風險 (參考 SKILL.md §7.2)")
    elif "甜蜜點" in overall_verdict:
        actions.append("KPI 落在甜蜜點,維持現設計作為量產基準")
        actions.append("建議量產公差鎖 ±1.5g (±1K KPI 變動)")
    elif "末段假性過充" in overall_verdict:
        actions.append("末段 SH 趨近 0 是穩態特徵,非真實過充,無需行動")
        actions.append("若需驗證 SH,改用 ON 段全程平均或啟動段 (3~5 min)")
    elif "EV 過熱段過長" in overall_verdict:
        actions.append("蒸發器過熱段過長,試作期可縮小蒸發面積 5~10%")
    elif "EV 低溫差" in overall_verdict:
        actions.append("EV 設計較保守,可考慮縮小蒸發面積 5~10%")
        actions.append("或確認是否為量產甜蜜點 (低 TD = 結霜平衡設計)")
    elif "EV 高溫差" in overall_verdict:
        actions.append("EV 高溫差為設計瓶頸,建議增大蒸發面積 5~10% 或加強風量")
    elif "冷凝過冷過量" in overall_verdict:
        actions.append("冷凝器過冷過量,可能是充填過多或冷凝器偏小")
        actions.append("建議:驗證多冷媒量 SC 變化率,或增大冷凝面積 5~10%")
    elif "冷凝過冷不足" in overall_verdict:
        actions.append("冷凝過冷不足,建議驗證充填量或冷凝器規格")
    else:
        actions.append("單項偏移,依規範 §3.4 判定矩陣個別分析")
        actions.append("建議諮詢 NotebookLM 取得完整物理意義解讀")

    actions.append("諮詢 NotebookLM 53b2c193-1037-42cc-bd51-4820d98ec2eb 取得交叉驗證")
    return actions


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(
        description="產生冰箱製冷 KPI 報告 (Markdown)"
    )
    parser.add_argument("--csv", required=True, help="測試 CSV 路徑")
    parser.add_argument("--model", required=True, help="機種型號,例 SR-C58DV")
    parser.add_argument("--capacity", type=int, required=True, help="容量 (L)")
    parser.add_argument("--dimensions", required=True, help="長寬高,例 1830x720x740")
    parser.add_argument("--compressor", required=True, help="壓縮機型號")
    parser.add_argument("--refrigerant", default="R600a", help="冷媒,預設 R600a")
    parser.add_argument("--charge", type=float, required=True, help="充填量 (g)")
    parser.add_argument("--test-date", required=True, help="測試日期,例 2026-07-06")
    parser.add_argument("--env-temp", type=float, default=None, help="環境溫度 (°C)")
    parser.add_argument("--env-rh", type=float, default=None, help="相對濕度 (RH 0-100), 用於防結露計算")
    parser.add_argument("--sample-id", default="#1", help="樣機編號")
    parser.add_argument("--title", default="製冷性能 KPI 分析", help="報告標題")
    parser.add_argument("--version", default="1", help="版本號")
    parser.add_argument("--threshold-on", type=float, default=5.0)
    parser.add_argument("--n-minutes", type=float, default=5.0)
    parser.add_argument("--conclusion", default="(待三寶依實際結果填寫)")
    parser.add_argument("--output", "-o", required=True, help="輸出 Markdown 檔案路徑")
    args = parser.parse_args()

    try:
        report = build_report(
            args.csv,
            model=args.model,
            capacity=args.capacity,
            dimensions=args.dimensions,
            compressor=args.compressor,
            refrigerant=args.refrigerant,
            charge=args.charge,
            test_date=args.test_date,
            env_temp=args.env_temp,
            env_rh=args.env_rh,
            sample_id=args.sample_id,
            title=args.title,
            version=args.version,
            threshold_on=args.threshold_on,
            n_minutes=args.n_minutes,
            conclusion=args.conclusion,
        )
    except ValueError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 2

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report, encoding="utf-8")
    print(f"[INFO] 報告已寫入 {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())