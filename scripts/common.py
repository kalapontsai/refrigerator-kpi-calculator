"""
compressor_kpi_calculate - 共用工具模組
========================================

提供:
- load_test_csv()    載入 GX20 匯出的測試 CSV,欄位標準化
- REQUIRED_COLUMNS   必填欄位清單 (12 項)
- COLUMN_ALIASES     欄位別名對應表
- compressor_state() 壓縮機 ON/OFF 序列
- detect_defrost()   除霜段偵測 (三條件 AND)
- defrost_mask()     計算除霜遮罩
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# 必填欄位 (依規範 §1.1,缺一不可)
# ---------------------------------------------------------------------------
REQUIRED_COLUMNS = [
    "datetime", "F", "R",
    "EV-in", "EV-out", "COND-mid", "COND-out",
    "Dis", "Suction",
    "V", "I", "W",
]

# 選填欄位
OPTIONAL_COLUMNS = ["FR", "V_box"]


# ---------------------------------------------------------------------------
# 欄位別名對應表
# ---------------------------------------------------------------------------
COLUMN_ALIASES = {
    # datetime
    "datetime": "datetime",
    "time": "datetime",
    "時間": "datetime",
    "日期時間": "datetime",
    "timestamp": "datetime",

    # F (冷凍庫)
    "f": "F", "freezer": "F", "freezer_temp": "F", "freezer_temperature": "F",
    "冷凍庫": "F", "冷凍": "F", "冷凍室": "F", "冷凍室溫度": "F",

    # R (冷藏庫)
    "r": "R", "fridge": "R", "fridge_temp": "R", "fridge_temperature": "R",
    "冷藏庫": "R", "冷藏": "R", "冷藏室": "R", "冷藏室溫度": "R",

    # EV-in
    "ev-in": "EV-in", "ev_in": "EV-in", "evap-in": "EV-in", "evap_in": "EV-in",
    "evaporator-in": "EV-in", "evaporator_in": "EV-in",
    "蒸發入口": "EV-in", "蒸發器入口": "EV-in",

    # EV-out
    "ev-out": "EV-out", "ev_out": "EV-out", "evap-out": "EV-out", "evap_out": "EV-out",
    "evaporator-out": "EV-out", "evaporator_out": "EV-out",
    "蒸發出口": "EV-out", "蒸發器出口": "EV-out",

    # COND-mid
    "cond-mid": "COND-mid", "cond_mid": "COND-mid",
    "condenser-mid": "COND-mid", "condenser_mid": "COND-mid",
    "condmid": "COND-mid",
    "冷凝中段": "COND-mid", "冷凝管中段": "COND-mid",

    # COND-out
    "cond-out": "COND-out", "cond_out": "COND-out",
    "condenser-out": "COND-out", "condenser_out": "COND-out",
    "condout": "COND-out",
    "冷凝出口": "COND-out", "冷凝管出口": "COND-out",

    # Dis (壓縮機吐出)
    "dis": "Dis", "discharge": "Dis", "discharg": "Dis", "comp_dis": "Dis",
    "吐出": "Dis", "排氣": "Dis", "壓縮機吐出": "Dis", "壓縮機吐出管": "Dis",

    # Suction (壓縮機吸入)
    "suction": "Suction", "suc": "Suction", "comp_suc": "Suction",
    "吸氣": "Suction", "吸入": "Suction", "壓縮機吸入": "Suction", "壓縮機吸入管": "Suction",

    # V (電壓)
    "v": "V", "volt": "V", "voltage": "V", "v_volt": "V",
    "電壓": "V",

    # I (電流)
    "i": "I", "current": "I", "amp": "I",
    "電流": "I",

    # W (功率)
    "w": "W", "power": "W", "watts": "W", "p": "W",
    "功率": "W",

    # FR (保鮮室,選填)
    "fr": "FR", "fresh": "FR", "fresh_room": "FR",
    "保鮮室": "FR", "保鮮": "FR", "微凍": "FR", "微凍室": "FR",

    # V_box (蔬果箱,選填,與電壓 V 撞名時區分)
    "v_box": "V_box", "vege": "V_box", "vegetable": "V_box", "veg": "V_box",
    "蔬果箱": "V_box", "蔬果": "V_box", "菜箱": "V_box",
}


# ---------------------------------------------------------------------------
# CSV 載入
# ---------------------------------------------------------------------------
def load_test_csv(path: str | Path) -> pd.DataFrame:
    """載入 GX20 匯出的測試 CSV,自動處理 BOM、編碼、別名。

    必填欄位 (12 項) 若有缺漏,拋出 ValueError 並列出缺漏欄位。

    Returns
    -------
    pd.DataFrame
        欄位順序:datetime, F, R, [FR], EV-in, EV-out, COND-mid, COND-out,
                  Dis, Suction, [V_box], V, I, W
        datetime 已轉 datetime64[ns],已排序去重。

    Raises
    ------
    ValueError
        缺少必要欄位時,訊息包含缺漏欄位名稱
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"找不到 CSV: {p}")

    # 嘗試編碼
    df = None
    for enc in ("utf-8-sig", "utf-8", "cp950", "big5", "latin-1"):
        try:
            df = pd.read_csv(p, encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    if df is None:
        raise UnicodeDecodeError(f"無法解碼 {p} (嘗試 utf-8-sig/cp950/big5/latin-1)")

    # 處理重複 V 欄位 (蔬果箱 vs 電壓)
    # pandas 讀進來會把第二個 V 命名為 V.1,但這時 V 也是 'V',需要區分
    raw_cols = list(df.columns)
    v_positions = [i for i, c in enumerate(raw_cols) if str(c).strip().lower().rstrip(".0123456789") == "v"]
    has_duplicate_v = len(v_positions) >= 2

    new_cols = list(raw_cols)
    if has_duplicate_v:
        new_cols[v_positions[0]] = "__V_extra__"
    df.columns = new_cols

    # 套用別名 (含 V.1 → V 別名)
    rename_map = {}
    for c in df.columns:
        if c == "__V_extra__":
            continue
        key = str(c).strip().lower()
        # V.1 / V.2 / ... 一律當作電壓
        if key.startswith("v.") and key[2:].replace(".", "").isdigit():
            rename_map[c] = "V"
            continue
        if key in COLUMN_ALIASES:
            rename_map[c] = COLUMN_ALIASES[key]
    df = df.rename(columns=rename_map)

    # __V_extra__ → V_box (蔬果箱)
    if "__V_extra__" in df.columns:
        df = df.rename(columns={"__V_extra__": "V_box"})

    # datetime 處理
    if "datetime" not in df.columns:
        # 嘗試第一欄
        first = df.columns[0]
        try:
            pd.to_datetime(df[first].iloc[0])
            df = df.rename(columns={first: "datetime"})
        except Exception:
            raise ValueError(f"{p} 找不到時間欄位 (第一欄 '{first}' 無法解析為時間)")

    df["datetime"] = pd.to_datetime(df["datetime"])
    df = df.sort_values("datetime").drop_duplicates("datetime").reset_index(drop=True)

    # 檢查必填欄位
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(
            f"測試 CSV 缺少必要欄位: {', '.join(missing)}\n"
            f"檔案: {p}\n"
            f"請檢查 GX20 匯出設定,或重新提供完整資料後通知三寶繼續。"
        )

    # 缺值線性內插 (溫度欄)
    temp_cols = ["F", "R", "EV-in", "EV-out", "COND-mid", "COND-out", "Dis", "Suction"]
    for c in temp_cols:
        if c in df.columns:
            df[c] = df[c].interpolate(method="linear", limit_direction="both")

    # 重新排列欄位順序
    front = ["datetime", "F", "R"]
    if "FR" in df.columns:
        front.append("FR")
    middle = ["EV-in", "EV-out", "COND-mid", "COND-out", "Dis", "Suction"]
    if "V_box" in df.columns:
        middle.append("V_box")
    back = ["V", "I", "W"]
    ordered = front + middle + back
    other = [c for c in df.columns if c not in ordered]
    df = df[ordered + other]

    return df


# ---------------------------------------------------------------------------
# 壓縮機狀態
# ---------------------------------------------------------------------------
def compressor_state(W: pd.Series, threshold_on: float = 5.0) -> pd.Series:
    """壓縮機 ON/OFF。W >= threshold_on → True (ON)。"""
    return (W >= threshold_on).astype(bool)


# ---------------------------------------------------------------------------
# 除霜段偵測 (三條件 AND)
# ---------------------------------------------------------------------------
def detect_defrost(
    df: pd.DataFrame,
    *,
    threshold_on: float = 5.0,
    off_minutes: int = 60,
    heater_w: float = 150.0,
    heater_min_minutes: int = 1,
    freezer_rise_c: float = 5.0,
) -> pd.DataFrame:
    """偵測除霜段,三條件全部成立才視為除霜段:

    ① 連續壓縮機 OFF (W<threshold_on) ≥ off_minutes 分鐘
    ② 之後壓縮機 OFF 結束後,出現 W≥heater_w 連續 ≥ heater_min_minutes 分鐘 (加熱器)
    ③ 冷凍庫溫度連續上升 ≥ freezer_rise_c °C

    Returns
    -------
    pd.DataFrame
        columns: start, end, type, reason
    """
    if df.empty or "W" not in df.columns or "F" not in df.columns:
        return pd.DataFrame(columns=["start", "end", "type", "reason"])

    comp_on = compressor_state(df["W"].values, threshold_on)
    W = df["W"].values
    F = df["F"].values
    n = len(df)
    # 計算相鄰時間差 (秒)
    if n >= 2:
        dt_sec = (df["datetime"].diff().dt.total_seconds().median()) or 60.0
    else:
        dt_sec = 60.0

    defrosts = []
    i = 0
    while i < n:
        # 條件 ①:找 OFF 段起點
        if comp_on[i]:
            i += 1
            continue
        off_start = i
        while i < n and not comp_on[i]:
            i += 1
        off_end = i
        off_dur_min = (off_end - off_start) * dt_sec / 60.0
        if off_dur_min < off_minutes:
            continue

        # 條件 ②:OFF 結束後找 heater_w 段
        heater_start = i
        while i < n and not (W[i] >= heater_w):
            i += 1
        if i >= n:
            break
        heater_end = i
        heater_dur_min = (heater_end - heater_start) * dt_sec / 60.0
        if heater_dur_min < heater_min_minutes:
            i = heater_end
            continue

        # 條件 ③:找 F 上升 ≥ freezer_rise_c
        f_start = F[heater_end - 1] if heater_end > 0 else F[0]
        rise_target = f_start + freezer_rise_c
        j = heater_end
        while j < n and F[j] < rise_target:
            j += 1
        if j >= n:
            i = j
            continue

        # 三條件 AND 成立 → 記錄除霜段
        defrosts.append({
            "start": df["datetime"].iloc[off_start],
            "end": df["datetime"].iloc[min(j, n - 1)],
            "type": "defrost",
            "reason": f"OFF {off_dur_min:.0f}min + heater {heater_dur_min:.1f}min + F↑{freezer_rise_c}°C",
        })
        i = j

    return pd.DataFrame(defrosts)


def defrost_mask(
    df: pd.DataFrame,
    defrosts: pd.DataFrame,
    buffer_minutes: int = 5,
) -> np.ndarray:
    """計算除霜遮罩 (True = 在除霜段或緩衝區內)。"""
    mask = np.zeros(len(df), dtype=bool)
    if defrosts.empty:
        return mask
    dt = df["datetime"]
    for _, row in defrosts.iterrows():
        start = row["start"] - pd.Timedelta(minutes=buffer_minutes)
        end = row["end"] + pd.Timedelta(minutes=buffer_minutes)
        mask |= ((dt >= start) & (dt <= end)).values
    return mask


# ---------------------------------------------------------------------------
# 採樣頻率推算
# ---------------------------------------------------------------------------
def infer_sample_seconds(df: pd.DataFrame) -> float:
    """從 datetime 推算平均採樣間隔 (秒)。"""
    if len(df) < 2:
        return 60.0
    diffs = df["datetime"].diff().dt.total_seconds().dropna()
    return float(diffs.median())


# ---------------------------------------------------------------------------
# 找出 ON 段
# ---------------------------------------------------------------------------
def find_on_segments(comp_on: np.ndarray) -> list[dict]:
    """把壓縮機 ON 序列切成連續 ON 段。

    Returns
    -------
    list of dict
        [{start_idx, end_idx, length}, ...]
    """
    segments = []
    n = len(comp_on)
    i = 0
    while i < n:
        if not comp_on[i]:
            i += 1
            continue
        start = i
        while i < n and comp_on[i]:
            i += 1
        segments.append({
            "start_idx": start,
            "end_idx": i - 1,
            "length": i - start,
        })
    return segments


# ---------------------------------------------------------------------------
# ON 段末 10 分鐘取樣 (2026-07-09 由 5 分鐘拉長)
# ---------------------------------------------------------------------------
def last_n_min_mask(
    comp_on: np.ndarray,
    sample_seconds: float,
    n_minutes: float = 10.0,
) -> np.ndarray:
    """標記每個 ON 段的「末 N 分鐘」資料點 (True = 在末段內)。"""
    mask = np.zeros(len(comp_on), dtype=bool)
    n_points = max(1, int(round(n_minutes * 60 / sample_seconds)))
    segments = find_on_segments(comp_on)
    for seg in segments:
        end = seg["end_idx"]
        start = max(seg["start_idx"], end - n_points + 1)
        mask[start:end + 1] = True
    return mask