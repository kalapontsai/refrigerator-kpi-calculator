"""
compressor_kpi_calculate - KPI 計算主程式
=========================================

從測試 CSV 計算:
1. 8 個溫度點的統計 (平均/最大/最小/標準差) — 取 ON 段末 10 分鐘
2. 製冷 KPI (SH_evap / SC / TD_evap) — 取 ON 段末 10 分鐘
3. KPI 判定結果 (依規範 §3.4 判定矩陣)
4. 多 cycle 比較表 (若有 ≥ 3 cycles)

CLI:
    python3 kpi_calc.py --csv PATH [--output-dir DIR] [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .common import (
    REQUIRED_COLUMNS,
    compressor_state,
    defrost_mask,
    detect_defrost,
    find_on_segments,
    infer_sample_seconds,
    last_n_min_mask,
    load_test_csv,
)


# ---------------------------------------------------------------------------
# KPI 甜蜜點定義 (依規範 §3.1~§3.3)
# ---------------------------------------------------------------------------
KPI_TARGETS = {
    "SH_evap": {"low": 1.0, "high": 3.0, "unit": "K", "label": "蒸發器過熱度"},
    "SC":      {"low": 2.0, "high": 3.0, "unit": "K", "label": "冷凝器過冷度"},
    "TD_evap": {"low": 5.0, "high": 10.0, "unit": "K", "label": "蒸發器溫差"},
}


# ---------------------------------------------------------------------------
# 8 溫度點統計
# ---------------------------------------------------------------------------
TEMP_COLS = ["F", "R", "EV-in", "EV-out", "COND-mid", "COND-out", "Dis", "Suction"]


def calc_8pt_stats(
    df: pd.DataFrame,
    *,
    threshold_on: float = 5.0,
    n_minutes: float = 10.0,
) -> dict[str, dict[str, float]]:
    """計算 8 溫度點的統計 (平均/最大/最小/標準差)。

    取樣規則: ON 段末 N 分鐘 (預設 10 分鐘,硬規則,2026-07-09 由 5 分鐘拉長)
    """
    comp_on = compressor_state(df["W"], threshold_on).values
    sample_sec = infer_sample_seconds(df)
    end_mask = last_n_min_mask(comp_on, sample_sec, n_minutes)

    work = df[end_mask].copy()
    if work.empty:
        return {col: {"avg": np.nan, "max": np.nan, "min": np.nan, "std": np.nan}
                for col in TEMP_COLS}

    stats = {}
    for col in TEMP_COLS:
        if col not in work.columns:
            stats[col] = {"avg": np.nan, "max": np.nan, "min": np.nan, "std": np.nan}
            continue
        s = work[col]
        stats[col] = {
            "avg": float(s.mean()),
            "max": float(s.max()),
            "min": float(s.min()),
            "std": float(s.std(ddof=1)) if len(s) > 1 else 0.0,
        }
    return stats


# ---------------------------------------------------------------------------
# 製冷 KPI 計算
# ---------------------------------------------------------------------------
def calc_kpi(
    df: pd.DataFrame,
    *,
    threshold_on: float = 5.0,
    n_minutes: float = 10.0,
) -> dict[str, dict[str, Any]]:
    """計算製冷 KPI (SH_evap / SC / TD_evap) 與判定結果。

    計算公式 (依規範 §3 + NLM 交叉驗證, 2026-07-09):
        SH_evap = EV-out − EV-in         (蒸發器出口過熱度,T_E ≈ T_EV-in)
        SC      = COND-mid − COND-out    (冷凝器過冷度,T_C ≈ T_COND-mid)
        TD_evap = F − EV-in              (蒸發器名義溫差,T_air,in ≈ T_F, T_E ≈ T_EV-in)

    注意:
        - 公式均不取絕對值 (因為物理上數值方向固定)
        - 若計算結果為負,代表數據異常或探頭位置錯誤
    """
    comp_on = compressor_state(df["W"], threshold_on).values
    sample_sec = infer_sample_seconds(df)
    end_mask = last_n_min_mask(comp_on, sample_sec, n_minutes)
    work = df[end_mask].copy()

    if work.empty:
        empty = {"value": np.nan, "target": "", "verdict": "N/A", "formula": ""}
        return {"SH_evap": empty, "SC": empty, "TD_evap": empty}

    # 計算數值 (2026-07-09 修正)
    sh = (work["EV-out"] - work["EV-in"]).mean()       # 蒸發器出口過熱度
    sc = (work["COND-mid"] - work["COND-out"]).mean()  # 冷凝器過冷度
    td = (work["F"] - work["EV-in"]).mean()            # 蒸發器名義溫差

    # 判定
    sh_verdict = _judge("SH_evap", float(sh))
    sc_verdict = _judge("SC", float(sc))
    td_verdict = _judge("TD_evap", float(td))

    return {
        "SH_evap": {
            "value": round(float(sh), 3),
            "target": "1 ~ 3 K",
            "verdict": sh_verdict,
            "formula": "EV-out − EV-in",
            "label": KPI_TARGETS["SH_evap"]["label"],
            "unit": "K",
        },
        "SC": {
            "value": round(float(sc), 3),
            "target": "2 ~ 3 K",
            "verdict": sc_verdict,
            "formula": "COND-mid − COND-out",
            "label": KPI_TARGETS["SC"]["label"],
            "unit": "K",
        },
        "TD_evap": {
            "value": round(float(td), 3),
            "target": "5 ~ 10 K",
            "verdict": td_verdict,
            "formula": "F − EV-in",
            "label": KPI_TARGETS["TD_evap"]["label"],
            "unit": "K",
        },
    }


def _judge(kpi_name: str, value: float) -> str:
    """依甜蜜點判定單一 KPI。

    重要提醒: 三個公式在物理上都有固定方向 (不會為負),若數值為負代表異常。

    SH_evap 判定注意: 末段 SH 趨近 0 是穩態特徵 (蒸發器完全穩態)。
    本規範未將其誤判為「過充」,而是標註為「末段假性過充」以提醒。
    """
    tgt = KPI_TARGETS[kpi_name]

    # 異常偵測:負值代表數據/探頭錯誤
    if value < 0:
        return f"異常 (負值={value:.2f})"

    if value < tgt["low"]:
        if kpi_name == "TD_evap":
            return "低溫差"  # < 5K,結霜平衡點,設計較保守
        elif kpi_name == "SH_evap":
            # 末段 SH 趨近 0 是穩態特徵,標註為「假性過充」以提醒
            return "末段假性過充" if value < 0.5 else "過充"
        return "不足"
    elif value > tgt["high"]:
        if kpi_name == "SH_evap":
            return "過熱段過長"  # SH > 3K,過熱段過長,充填可能不足
        elif kpi_name == "SC":
            return "過冷過量"  # SC > 3K,充填過多
        elif kpi_name == "TD_evap":
            return "高溫差"  # TD > 10K,設計瓶頸
    return "OK"


# ---------------------------------------------------------------------------
# 露點溫度計算 (Magnus 近似公式, 2026-07-09 新增)
# ---------------------------------------------------------------------------
def calc_dew_point(temp_c: float, rh_percent: float) -> float:
    """計算露點溫度 (Magnus 近似公式)。

    Parameters
    ----------
    temp_c : float
        環境溫度 (°C)
    rh_percent : float
        相對濕度 (%)

    Returns
    -------
    float
        露點溫度 (°C)

    公式
    ----
    gamma(T, RH) = a*T/(b+T) + ln(RH/100)
    T_dew = b * gamma / (a - gamma)
    a = 17.625, b = 243.04 (適用 -40°C ~ 50°C)
    """
    if rh_percent <= 0 or rh_percent > 100:
        return float("nan")
    a = 17.625
    b = 243.04
    import math
    gamma = (a * temp_c) / (b + temp_c) + math.log(rh_percent / 100.0)
    return b * gamma / (a - gamma)


# ---------------------------------------------------------------------------
# 極限 KPI (2026-07-09 大大新增)
# ---------------------------------------------------------------------------
EXTREME_LIMITS = {
    "T_Dis_max": {"limit": 107.0, "warn": 95.0, "unit": "°C", "label": "極限吐出溫度"},
    "SH_suction": {"low": 5.0, "high": 30.0, "warn_high": 50.0, "unit": "K", "label": "吸氣過熱度"},
    "delta_T_safety": {"limit": 0.0, "warn": 3.0, "unit": "K", "label": "防結露安全裕度"},
}


def calc_extreme_kpi(
    df: pd.DataFrame,
    *,
    threshold_on: float = 5.0,
    n_minutes: float = 10.0,
    env_temp: float | None = None,
    env_rh: float | None = None,
) -> dict[str, dict[str, Any]]:
    """計算極限 KPI:
        T_Dis_max: 整段 Dis 最大值 (絕對不可超過 107°C)
        SH_suction: ON 段末 10 分鐘,Suction − EV-in 平均
        delta_T_safety: ON 段末 10 分鐘,Suction − T_dew (防結露檢查)

    取樣規則 (與甜蜜點 KPI 不同):
        T_Dis_max: 整段最大值 (看真實最惡工況,含啟動/過渡)
        SH_suction / delta_T_safety: ON 段末 10 分鐘平均

    Parameters
    ----------
    env_temp : float, optional
        環境溫度 (°C), 防結露計算用
    env_rh : float, optional
        相對濕度 (%), 防結露計算用
    """
    sample_sec = infer_sample_seconds(df)

    # T_Dis_max: 整段最大值
    if "Dis" not in df.columns:
        t_dis_max = float("nan")
    else:
        t_dis_max = float(df["Dis"].max())

    # ON 段末 10 分鐘取樣 (給 SH_suction 與防結露)
    comp_on = compressor_state(df["W"], threshold_on).values
    end_mask = last_n_min_mask(comp_on, sample_sec, n_minutes)
    work = df[end_mask].copy()

    if work.empty:
        empty = {"value": float("nan"), "target": "", "verdict": "N/A", "formula": "", "unit": "", "label": ""}
        return {
            "T_Dis_max": {**empty, "value": t_dis_max, "target": "< 107 °C", "verdict": _judge_extreme("T_Dis_max", t_dis_max), "formula": "max(Dis)", "unit": "°C", "label": "極限吐出溫度"},
            "SH_suction": {**empty, "target": "5 ~ 30 K", "verdict": "N/A", "formula": "Suction − EV-in", "unit": "K", "label": "吸氣過熱度"},
            "delta_T_safety": {**empty, "target": "> 0 K", "verdict": "N/A", "formula": "Suction − T_dew", "unit": "K", "label": "防結露安全裕度"},
        }

    # SH_suction = Suction − EV-in
    if "Suction" in work.columns and "EV-in" in work.columns:
        sh_suc = float((work["Suction"] - work["EV-in"]).mean())
    else:
        sh_suc = float("nan")

    # 露點計算
    if env_temp is not None and env_rh is not None:
        t_dew = calc_dew_point(env_temp, env_rh)
    else:
        t_dew = None

    # 防結露安全裕度 = Suction − T_dew
    if t_dew is not None and "Suction" in work.columns:
        delta_safety = float(work["Suction"].mean() - t_dew)
    else:
        delta_safety = None

    return {
        "T_Dis_max": {
            "value": round(t_dis_max, 2),
            "target": "< 107 °C",
            "warn_threshold": 95.0,
            "verdict": _judge_extreme("T_Dis_max", t_dis_max),
            "formula": "max(Dis) [整段]",
            "label": EXTREME_LIMITS["T_Dis_max"]["label"],
            "unit": "°C",
        },
        "SH_suction": {
            "value": round(sh_suc, 2) if not np.isnan(sh_suc) else float("nan"),
            "target": "5 ~ 30 K",
            "warn_threshold": 50.0,
            "verdict": _judge_extreme("SH_suction", sh_suc),
            "formula": "Suction − EV-in [ON 末 10 分鐘]",
            "label": EXTREME_LIMITS["SH_suction"]["label"],
            "unit": "K",
        },
        "delta_T_safety": {
            "value": round(delta_safety, 2) if delta_safety is not None else None,
            "target": "> 0 K",
            "warn_threshold": 3.0,
            "verdict": _judge_extreme("delta_T_safety", delta_safety),
            "formula": "Suction − T_dew [ON 末 10 分鐘]",
            "label": EXTREME_LIMITS["delta_T_safety"]["label"],
            "unit": "K",
            "t_dew": round(t_dew, 2) if t_dew is not None else None,
            "env_temp": env_temp,
            "env_rh": env_rh,
        },
    }


def _judge_extreme(kpi_name: str, value: float) -> str:
    """判定極限 KPI。"""
    if value is None or np.isnan(value):
        return "N/A"

    if kpi_name == "T_Dis_max":
        # < 95: 安全, 95~107: 邊界, > 107: NG
        if value > EXTREME_LIMITS["T_Dis_max"]["limit"]:
            return "NG (>107°C 油溫劣化風險)"
        elif value > EXTREME_LIMITS["T_Dis_max"]["warn"]:
            return "邊界 (95~107°C 接近極限)"
        return "OK"

    if kpi_name == "SH_suction":
        if value < EXTREME_LIMITS["SH_suction"]["low"]:
            return "回熱不足 (<5K 結露風險)"
        elif value > EXTREME_LIMITS["SH_suction"]["warn_high"]:
            return "過熱過量 (>50K 體積效率差)"
        elif value > EXTREME_LIMITS["SH_suction"]["high"]:
            return "邊界 (30~50K)"
        return "OK"

    if kpi_name == "delta_T_safety":
        # 防結露: < 0 NG, 0~3 邊界, > 3 安全
        if value < EXTREME_LIMITS["delta_T_safety"]["limit"]:
            return "NG (會結露)"
        elif value < EXTREME_LIMITS["delta_T_safety"]["warn"]:
            return "邊界 (接近結露)"
        return "OK"

    return "N/A"


# ---------------------------------------------------------------------------
# 多 Cycle 比較
# ---------------------------------------------------------------------------
def calc_kpi_by_cycle(
    df: pd.DataFrame,
    *,
    threshold_on: float = 5.0,
    n_minutes: float = 10.0,
    exclude_defrost: bool = True,
) -> pd.DataFrame:
    """計算每個 ON cycle 的 KPI (末 10 分鐘平均)。

    Returns
    -------
    pd.DataFrame
        columns: cycle_id, start_time, end_time, on_count, SH_evap, SC, TD_evap, W_avg, Dis_avg
    """
    comp_on = compressor_state(df["W"], threshold_on).values
    sample_sec = infer_sample_seconds(df)
    segments = find_on_segments(comp_on)

    # 除霜遮罩
    if exclude_defrost:
        defrosts = detect_defrost(df, threshold_on=threshold_on)
        df_mask = defrost_mask(df, defrosts, buffer_minutes=5)
    else:
        df_mask = np.zeros(len(df), dtype=bool)

    rows = []
    n_points = max(1, int(round(n_minutes * 60 / sample_sec)))
    for i, seg in enumerate(segments, start=1):
        end = seg["end_idx"]
        start = max(seg["start_idx"], end - n_points + 1)

        # 排除除霜段
        seg_mask = np.zeros(len(df), dtype=bool)
        seg_mask[start:end + 1] = True
        valid = seg_mask & ~df_mask
        if valid.sum() == 0:
            continue

        work = df[valid]
        # 2026-07-09 修正公式
        sh = (work["EV-out"] - work["EV-in"]).mean()
        sc = (work["COND-mid"] - work["COND-out"]).mean()
        td = (work["F"] - work["EV-in"]).mean()
        w_avg = work["W"].mean()
        dis_avg = work["Dis"].mean()

        rows.append({
            "cycle_id": i,
            "start_time": df["datetime"].iloc[seg["start_idx"]],
            "end_time": df["datetime"].iloc[end],
            "on_count": seg["length"],
            "SH_evap": round(float(sh), 3),
            "SC": round(float(sc), 3),
            "TD_evap": round(float(td), 3),
            "W_avg": round(float(w_avg), 2),
            "Dis_avg": round(float(dis_avg), 2),
        })

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 整合分析
# ---------------------------------------------------------------------------
def analyze(
    csv_path: str | Path,
    *,
    threshold_on: float = 5.0,
    n_minutes: float = 10.0,
    exclude_defrost: bool = True,
    env_temp: float | None = None,
    env_rh: float | None = None,
) -> dict[str, Any]:
    """從 CSV 跑完整 KPI 分析,回傳結構化結果。

    Returns
    -------
    dict
        {
            "csv": str,
            "sample_seconds": float,
            "n_points": int,
            "duration_minutes": float,
            "n_cycles": int,
            "defrost_segments": [...],
            "stats_8pt": {F: {avg, max, min, std}, ...},
            "kpi": {SH_evap: {value, target, verdict, ...}, ...},
            "extreme_kpi": {T_Dis_max, SH_suction, delta_T_safety, ...},
            "kpi_by_cycle": DataFrame,
            "overall_verdict": str,
            "env_temp": float | None,
            "env_rh": float | None,
        }
    """
    df = load_test_csv(csv_path)
    sample_sec = infer_sample_seconds(df)
    duration_min = (df["datetime"].iloc[-1] - df["datetime"].iloc[0]).total_seconds() / 60.0
    comp_on = compressor_state(df["W"], threshold_on).values
    n_cycles = sum(1 for s in find_on_segments(comp_on))

    # 除霜段
    if exclude_defrost:
        defrosts = detect_defrost(df, threshold_on=threshold_on)
    else:
        defrosts = pd.DataFrame(columns=["start", "end", "type", "reason"])

    # 統計 + KPI
    stats = calc_8pt_stats(df, threshold_on=threshold_on, n_minutes=n_minutes)
    kpi = calc_kpi(df, threshold_on=threshold_on, n_minutes=n_minutes)
    extreme_kpi = calc_extreme_kpi(
        df, threshold_on=threshold_on, n_minutes=n_minutes,
        env_temp=env_temp, env_rh=env_rh,
    )
    by_cycle = calc_kpi_by_cycle(
        df, threshold_on=threshold_on, n_minutes=n_minutes, exclude_defrost=exclude_defrost
    )

    # 整體判定 (依規範 §3.4)
    overall = _overall_verdict(kpi)

    return {
        "csv": str(csv_path),
        "sample_seconds": round(sample_sec, 2),
        "n_points": len(df),
        "duration_minutes": round(duration_min, 1),
        "n_cycles": n_cycles,
        "defrost_segments": defrosts.to_dict("records"),
        "stats_8pt": stats,
        "kpi": kpi,
        "extreme_kpi": extreme_kpi,
        "kpi_by_cycle": by_cycle,
        "overall_verdict": overall,
        "env_temp": env_temp,
        "env_rh": env_rh,
    }


def _overall_verdict(kpi: dict) -> str:
    """依規範 §3.4 判定矩陣,給出整體判定。"""
    sh = kpi["SH_evap"]["verdict"]
    sc = kpi["SC"]["verdict"]
    td = kpi["TD_evap"]["verdict"]

    # 系統性欠充
    if "過熱段過長" in sh and "不足" in sc and "高溫差" in td:
        return "系統性欠充"
    # 系統性過充
    if "過充" in sh and "過冷過量" in sc and "低溫差" in td:
        return "系統性過充"
    # 甜蜜點
    if sh == "OK" and sc == "OK" and td == "OK":
        return "甜蜜點 (量產基準)"
    # 末段假性過充 (末段 SH 趨近 0 是穩態特徵)
    if "末段假性過充" in sh and sc == "OK" and td == "OK":
        return "末段假性過充 (穩態特徵, 無需行動)"
    if "末段假性過充" in sh and "過冷過量" in sc and td == "OK":
        return "SC 過冷過量, SH 為末段假性 (需多 cycle / 補 P_cond 驗證)"
    # EV 過熱段過長
    if "過熱段過長" in sh and sc == "OK" and td == "OK":
        return "EV 過熱段過長"
    # EV 低溫差 (設計較保守 / 換熱面積偏大)
    if sh == "OK" and sc == "OK" and "低溫差" in td:
        return "EV 低溫差 (設計較保守)"
    # EV 高溫差 (設計瓶頸)
    if sh == "OK" and sc == "OK" and "高溫差" in td:
        return "EV 高溫差 (設計瓶頸)"
    # 冷凝過冷過量
    if sh == "OK" and "過冷過量" in sc and td == "OK":
        return "冷凝過冷過量"
    # 冷凝過冷不足
    if sh == "OK" and "不足" in sc and td == "OK":
        return "冷凝過冷不足"
    return "單項偏移, 需個別分析"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(
        description="計算冰箱製冷 KPI (8 溫度點統計 + SH/SC/TD + 極限 KPI)"
    )
    parser.add_argument("--csv", required=True, help="測試 CSV 路徑")
    parser.add_argument("--threshold-on", type=float, default=5.0,
                        help="壓縮機 ON 門檻 (W), 預設 5")
    parser.add_argument("--n-minutes", type=float, default=10.0,
                        help="ON 段末段取樣分鐘數, 預設 10 (2026-07-09 由 5 分鐘拉長)")
    parser.add_argument("--no-defrost", action="store_true",
                        help="不排除除霜段")
    parser.add_argument("--env-temp", type=float, default=None,
                        help="環境溫度 (°C), 用於防結露計算")
    parser.add_argument("--env-rh", type=float, default=None,
                        help="相對濕度 (RH 0-100), 用於防結露計算")
    parser.add_argument("--json", action="store_true", help="JSON 輸出")
    parser.add_argument("--output-dir", type=str, default=None,
                        help="輸出目錄 (會寫 kpi_summary.json + kpi_by_cycle.csv)")
    args = parser.parse_args()

    try:
        result = analyze(
            args.csv,
            threshold_on=args.threshold_on,
            n_minutes=args.n_minutes,
            exclude_defrost=not args.no_defrost,
            env_temp=args.env_temp,
            env_rh=args.env_rh,
        )
    except ValueError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 2

    if args.json:
        # 將 DataFrame 轉 dict
        out = dict(result)
        out["kpi_by_cycle"] = result["kpi_by_cycle"].to_dict("records")
        print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    else:
        _print_human(result)

    if args.output_dir:
        out_dir = Path(args.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        # JSON summary
        out = dict(result)
        out["kpi_by_cycle"] = result["kpi_by_cycle"].to_dict("records")
        (out_dir / "kpi_summary.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
        # CSV by cycle
        result["kpi_by_cycle"].to_csv(
            out_dir / "kpi_by_cycle.csv", index=False, encoding="utf-8-sig"
        )
        print(f"\n[INFO] 結果已寫入 {out_dir}/", file=sys.stderr)

    return 0


def _print_human(result: dict) -> None:
    """人性化輸出。"""
    print("=" * 70)
    print(f"測試 CSV: {result['csv']}")
    print(f"採樣頻率: {result['sample_seconds']:.1f} 秒/筆")
    print(f"資料筆數: {result['n_points']} 筆")
    print(f"測試時長: {result['duration_minutes']:.1f} 分鐘")
    print(f"ON 循環數: {result['n_cycles']} cycles")
    print(f"除霜段數: {len(result['defrost_segments'])} 段")
    print("=" * 70)

    print("\n[8 溫度點統計 - ON 段末 10 分鐘]")
    print(f"{'溫度點':12s} {'平均':>8s} {'最大':>8s} {'最小':>8s} {'標準差':>8s}")
    print("-" * 50)
    for col, st in result["stats_8pt"].items():
        print(f"{col:12s} {st['avg']:8.2f} {st['max']:8.2f} {st['min']:8.2f} {st['std']:8.2f}")

    print("\n[製冷 KPI]")
    print(f"{'KPI':12s} {'實測':>10s} {'目標':>10s} {'判定':>10s}")
    print("-" * 50)
    for name, k in result["kpi"].items():
        print(f"{k['label']:12s} {k['value']:8.3f} K {k['target']:>10s} {k['verdict']:>10s}")

    print("\n[極限 KPI] (2026-07-09 新增)")
    print(f"{'指標':18s} {'實測':>10s} {'目標':>10s} {'判定':>20s}")
    print("-" * 65)
    for name, k in result["extreme_kpi"].items():
        val_str = f"{k['value']:8.2f} {k['unit']}" if k['value'] is not None else "N/A"
        print(f"{k['label']:18s} {val_str:>10s} {k['target']:>10s} {k['verdict']:>20s}")
    # 露點與環境資訊
    if result['extreme_kpi']['delta_T_safety'].get('t_dew') is not None:
        print(f"  └ 環境 {result['env_temp']}°C / {result['env_rh']}% → 露點 {result['extreme_kpi']['delta_T_safety']['t_dew']}°C")

    print(f"\n[整體判定]: {result['overall_verdict']}")

    if not result["kpi_by_cycle"].empty:
        print(f"\n[各 Cycle KPI] (n={len(result['kpi_by_cycle'])})")
        print(result["kpi_by_cycle"].to_string(index=False))


if __name__ == "__main__":
    sys.exit(main())