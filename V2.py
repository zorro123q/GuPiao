# gui.py - 量化选股预测 + 交易记录 GUI（自动获取价格）
import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
import sys
import threading
from datetime import datetime, timedelta

# 把 gupiao 项目加入路径
# 优先使用环境变量 GP_DIR；如果没有设置，就使用你原来的项目路径；如果路径不存在，则退回当前文件目录。
DEFAULT_GP_DIR = r"C:\Users\Administrator\Desktop\文件管理\W\gp\1\gupiao"
GP_DIR = os.environ.get("GP_DIR", DEFAULT_GP_DIR)

if os.path.exists(GP_DIR):
    sys.path.insert(0, GP_DIR)
    os.chdir(GP_DIR)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, BASE_DIR)

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trades.json")


def load_trades():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_trades(trades):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(trades, f, ensure_ascii=False, indent=2)


def format_price(v):
    if v is None or v == "":
        return "—"
    try:
        return f"¥{float(v):.2f}"
    except (ValueError, TypeError):
        return str(v)


def format_pnl(v):
    if v is None or v == "":
        return "—"
    try:
        return f"{float(v):+.2f}%"
    except (ValueError, TypeError):
        return str(v)


class TradeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("量化选股交易记录 v2.0")
        self.root.geometry("1180x760")
        self.root.resizable(True, True)

        self.trades = load_trades()
        self._ds = None  # 延迟初始化数据源

        # ---- 顶部：选股预测 ----
        predict_frame = ttk.LabelFrame(root, text="选股预测", padding=10)
        predict_frame.pack(fill="x", padx=10, pady=5)

        row1 = ttk.Frame(predict_frame)
        row1.pack(fill="x", pady=2)

        ttk.Label(row1, text="策略:").pack(side="left", padx=2)
        self.strategy_var = tk.StringVar(value="overnight_v2_3")
        ttk.Combobox(row1, textvariable=self.strategy_var,
                     values=["overnight_v1", "overnight_v2", "overnight_v2_3"],
                     width=15, state="readonly").pack(side="left", padx=2)

        ttk.Label(row1, text="资金:").pack(side="left", padx=(20, 2))
        self.cash_var = tk.StringVar(value="3000")
        ttk.Entry(row1, textvariable=self.cash_var, width=8).pack(side="left", padx=2)

        ttk.Label(row1, text="候选数:").pack(side="left", padx=(10, 2))
        self.candidates_var = tk.StringVar(value="220")
        ttk.Entry(row1, textvariable=self.candidates_var, width=6).pack(side="left", padx=2)

        ttk.Label(row1, text="均成交额(亿):").pack(side="left", padx=(10, 2))
        self.min_amt_var = tk.StringVar(value="1.5")
        ttk.Entry(row1, textvariable=self.min_amt_var, width=6).pack(side="left", padx=2)

        self.run_btn = ttk.Button(row1, text="开始选股", command=self.run_prediction)
        self.run_btn.pack(side="left", padx=(20, 5))

        self.pred_status = ttk.Label(row1, text="就绪", foreground="gray")
        self.pred_status.pack(side="left", padx=10)

        # 预测结果
        row2 = ttk.Frame(predict_frame)
        row2.pack(fill="x", pady=2)
        ttk.Label(row2, text='预测结果（选中 → 记入交易）').pack(side="left")

        pred_columns = ("代码", "名称", "行业", "当前价", "评分", "建议仓位", "市场")
        self.pred_tree = ttk.Treeview(predict_frame, columns=pred_columns, show="headings", height=3)
        for col, w in zip(pred_columns, [80, 80, 80, 70, 60, 100, 60]):
            self.pred_tree.heading(col, text=col)
            self.pred_tree.column(col, width=w, anchor="center")
        self.pred_tree.pack(fill="x", pady=3)

        pred_btn_frame = ttk.Frame(predict_frame)
        pred_btn_frame.pack(fill="x")
        ttk.Button(pred_btn_frame, text="记入交易记录", command=self.pred_to_trade).pack(side="left", padx=5)

        # ---- 统计栏 ----
        self.stats_label = ttk.Label(root, text="", font=("Microsoft YaHei", 10))
        self.stats_label.pack(fill="x", padx=10, pady=2)

        # ---- 中部：交易记录 ----
        mid_frame = ttk.LabelFrame(root, text="交易记录（双击编辑）", padding=5)
        mid_frame.pack(fill="both", expand=True, padx=10, pady=5)

        columns = ("选股日期", "代码", "名称", "行业", "尾盘价", "买入日", "买入时间", "买入价", "卖出日", "卖出时间", "卖出价", "盈亏")
        self.tree = ttk.Treeview(mid_frame, columns=columns, show="headings", height=15)
        for col, w in zip(columns, [90, 70, 80, 80, 70, 90, 70, 70, 90, 70, 70, 70]):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=w, anchor="center")

        scrollbar = ttk.Scrollbar(mid_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.on_double_click)

        # ---- 底部 ----
        bottom_frame = ttk.Frame(root)
        bottom_frame.pack(fill="x", padx=10, pady=5)

        ttk.Button(bottom_frame, text="手动添加", command=self.open_add_dialog).pack(side="left", padx=5)
        ttk.Button(bottom_frame, text="自动获取价格", command=self.auto_fetch_prices).pack(side="left", padx=5)
        ttk.Button(bottom_frame, text="刷新尾盘价", command=self.refresh_tail_prices).pack(side="left", padx=5)
        ttk.Button(bottom_frame, text="删除选中", command=self.delete_selected).pack(side="left", padx=5)
        ttk.Button(bottom_frame, text="导出 CSV", command=self.export_csv).pack(side="left", padx=5)
        ttk.Button(bottom_frame, text="刷新", command=self.refresh).pack(side="left", padx=5)

        self.refresh()

    # ========== 数据源（延迟初始化） ==========

    def get_ds(self):
        if self._ds is None:
            from datasources.eastmoney import EastmoneyDataSource
            self._ds = EastmoneyDataSource()
        return self._ds

    def secid_from_code(self, code):
        """根据代码推断 secid：6开头=1.xxxxxx，0/3开头=0.xxxxxx"""
        code = str(code).zfill(6)
        if code.startswith("6"):
            return f"1.{code}"
        else:
            return f"0.{code}"

    @staticmethod
    def is_empty_price(v):
        """判断价格是否为空；0 也按空处理，避免误算。"""
        if v is None or v == "":
            return True
        try:
            return float(v) <= 0
        except (TypeError, ValueError):
            return True

    @staticmethod
    def next_workday(dt):
        """简单顺延到下一个工作日。法定节假日仍由自动取价时的交易日校正处理。"""
        dt = dt + timedelta(days=1)
        while dt.weekday() >= 5:  # 5=周六，6=周日
            dt = dt + timedelta(days=1)
        return dt

    @staticmethod
    def get_price_at_or_after(day_trends, target_time):
        """取某个时间点价格；没有精确分钟时，取之后最近一笔。"""
        price = day_trends.get(target_time)
        if price:
            return target_time, price

        candidates = [(t, p) for t, p in day_trends.items() if t >= target_time]
        if not candidates:
            return None, None
        candidates.sort(key=lambda x: x[0])
        return candidates[0]

    # ========== 自动获取价格 ==========

    def _fetch_trends(self, secid, beg_date):
        """获取分时数据，返回 {日期字符串: {time: price}} 字典
        买入价 = 9:30 价格, 卖出价 = 10:30 价格
        """
        import requests
        import urllib3
        urllib3.disable_warnings()

        for key in list(os.environ.keys()):
            if "proxy" in key.lower():
                os.environ.pop(key, None)

        url = "https://push2his.eastmoney.com/api/qt/stock/trends2/get"
        params = {
            "ut": "fa5fd1943c7b386f172d6893dbfba10b",
            "secid": secid,
            "fields1": "f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13",
            "fields2": "f51,f52,f53,f54,f55,f56,f57,f58",
            "iscr": 0,
            "ndays": 5,
            "beg": beg_date,
        }

        r = requests.get(url, params=params, proxies={"http": None, "https": None}, timeout=15)
        data = r.json()
        trends = (data.get("data") or {}).get("trends") or []

        result = {}
        for t in trends:
            parts = t.split(",")
            if len(parts) < 3:
                continue
            dt = parts[0]           # "2026-06-24 09:30"
            price = float(parts[2])  # 实时价
            date_str = dt[:10]
            time_str = dt[11:16].replace(":", "")  # "0930"

            if date_str not in result:
                result[date_str] = {}
            result[date_str][time_str] = price

        return result

    def _find_trade_date(self, target_date, available_dates, for_sell=False):
        """在交易日列表里找目标日期。
        - 如果目标日期正好有数据，直接使用。
        - 如果目标日期休市，顺延到之后第一个有数据的交易日。
        - 如果目标日期还在未来、接口没有数据，则返回 None，避免用历史价格误填。
        """
        sorted_dates = sorted(available_dates)
        if not sorted_dates:
            return None, None  # (found_date, was_adjusted)

        if target_date in available_dates:
            return target_date, False

        for d in sorted_dates:
            if d >= target_date:
                return d, True

        # 重点修复：不要把未来日期硬填成最近一个历史交易日
        return None, None

    def auto_fetch_prices(self):
        """自动获取价格。

        新版规则：
        - 尾盘买入模式：买入价默认使用 pred_price，不再被 9:30 价格覆盖。
        - 如果买入价为空，则按交易模式补价格：tail 模式取 14:50，next_open 模式取 9:30。
        - 卖出价统一按 sell_time 获取，默认 10:30。
        - 未来日期没有行情数据时，不再用最近历史交易日硬填。
        """
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请先选中需要获取价格的行\n（买入日和卖出日必须已填写）")
            return

        indices = [self.tree.index(s) for s in selected]
        if not indices:
            return

        missing_dates = []
        for idx in indices:
            t = self.trades[idx]
            if not str(t.get("buy_date", "")).strip():
                missing_dates.append(f"{t.get('code','?')} 缺少买入日")
            if not str(t.get("sell_date", "")).strip():
                missing_dates.append(f"{t.get('code','?')} 缺少卖出日")
        if missing_dates:
            messagebox.showinfo("日期缺失", "以下记录缺少买入/卖出日:\n" + "\n".join(missing_dates[:5]))
            return

        self.auto_fetch_status = ttk.Label(self.root, text="正在从东方财富获取分时价格...", foreground="blue")
        self.auto_fetch_status.pack(side="bottom", padx=10, pady=2)

        def _fetch():
            updated = 0
            not_found = 0
            adjustments = []
            errors = []

            for idx in indices:
                trade = self.trades[idx]
                code = str(trade.get("code", "")).strip()
                if not code:
                    continue

                secid = self.secid_from_code(code)
                buy_date_raw = str(trade.get("buy_date", "")).strip()
                sell_date_raw = str(trade.get("sell_date", "")).strip()

                # mode 用于兼容：
                # - tail_buy_next_1030_sell：当日尾盘买，次日 10:30 卖
                # - next_open_buy：次日 9:30 买，之后卖
                mode = trade.get("mode") or "tail_buy_next_1030_sell"
                buy_time = trade.get("buy_time") or ("1450" if mode.startswith("tail") else "0930")
                sell_time = trade.get("sell_time") or "1030"

                dates = [d for d in [buy_date_raw, sell_date_raw] if d]
                beg = min(dates).replace("-", "") if dates else ""

                try:
                    trends = self._fetch_trends(secid, beg)
                except Exception as e:
                    errors.append(f"{code} 分时数据获取失败: {e}")
                    continue

                available_dates = list(trends.keys())

                # 买入价：尾盘模式下通常已有 pred_price/buy_price，不强行覆盖。
                if buy_date_raw and self.is_empty_price(trade.get("buy_price")):
                    found_date, was_adjusted = self._find_trade_date(buy_date_raw, available_dates, for_sell=False)
                    if found_date:
                        day_trends = trends.get(found_date, {})
                        found_time, price = self.get_price_at_or_after(day_trends, buy_time)
                        if price:
                            trade["buy_price"] = round(price, 2)
                            updated += 1
                            if was_adjusted:
                                adjustments.append(
                                    f"{code} 买入日 {buy_date_raw}(休市) → 使用 {found_date} {found_time[:2]}:{found_time[2:]} ¥{price}"
                                )
                        else:
                            not_found += 1
                            errors.append(f"{code} 在 {found_date} 无{buy_time[:2]}:{buy_time[2:]}之后价格")
                    else:
                        not_found += 1
                        errors.append(f"{code} 买入日 {buy_date_raw} 暂无可用交易日数据")

                # 卖出价：默认获取 10:30；如果没有精确 10:30，取之后最近一笔。
                if sell_date_raw:
                    found_date, was_adjusted = self._find_trade_date(sell_date_raw, available_dates, for_sell=True)
                    if found_date:
                        day_trends = trends.get(found_date, {})
                        found_time, price = self.get_price_at_or_after(day_trends, sell_time)
                        if price:
                            trade["sell_price"] = round(price, 2)
                            updated += 1
                            if was_adjusted:
                                adjustments.append(
                                    f"{code} 卖出日 {sell_date_raw}(休市) → 使用 {found_date} {found_time[:2]}:{found_time[2:]} ¥{price}"
                                )
                        else:
                            not_found += 1
                            errors.append(f"{code} 在 {found_date} 无{sell_time[:2]}:{sell_time[2:]}之后价格")
                    else:
                        not_found += 1
                        errors.append(f"{code} 卖出日 {sell_date_raw} 暂无可用交易日数据")

                bp = trade.get("buy_price")
                sp = trade.get("sell_price")
                try:
                    bp = float(bp) if bp is not None and bp != "" else None
                    sp = float(sp) if sp is not None and sp != "" else None
                except (TypeError, ValueError):
                    bp, sp = None, None

                if bp and sp and bp > 0:
                    trade["pnl_pct"] = round((sp - bp) / bp * 100, 2)

            save_trades(self.trades)
            self.root.after(0, lambda: self._fetch_done(updated, not_found, errors, adjustments))

        threading.Thread(target=_fetch, daemon=True).start()

    def _fetch_done(self, updated, not_found, errors, adjustments):
        if hasattr(self, "auto_fetch_status"):
            self.auto_fetch_status.destroy()
        self.refresh()
        parts = [f"成功更新 {updated} 个价格\n尾盘买入=14:50 | 卖出=10:30"]
        if adjustments:
            parts.append(f"\n休市日自动调整 ({len(adjustments)}项):")
            parts.extend(adjustments[:5])
            if len(adjustments) > 5:
                parts.append(f"... 还有 {len(adjustments)-5} 项")
        if not_found:
            parts.append(f"\n{not_found} 个日期暂无数据")
        if errors:
            detail = "\n".join(errors[:5])
            if len(errors) > 5:
                detail += f"\n... 还有 {len(errors)-5} 条"
            parts.append(f"\n详情:\n{detail}")
        messagebox.showinfo("获取完成", "\n".join(parts))

    # ========== 刷新尾盘价 ==========

    def refresh_tail_prices(self):
        """根据选股日期，重新从东方财富获取当天 14:50 的尾盘价。
        如果是尾盘买入模式，同时同步 buy_price，保证收益按尾盘价计算。
        """
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请先选中需要刷新尾盘价的记录")
            return

        indices = [self.tree.index(s) for s in selected]

        self.tail_status = ttk.Label(self.root, text="正在获取尾盘价(14:50)...", foreground="blue")
        self.tail_status.pack(side="bottom", padx=10, pady=2)

        def _fetch():
            updated = 0
            errors = []

            for idx in indices:
                trade = self.trades[idx]
                code = str(trade.get("code", "")).strip()
                pred_date = str(trade.get("pred_date", "")).strip()
                if not code or not pred_date:
                    continue

                secid = self.secid_from_code(code)
                beg = pred_date.replace("-", "")

                try:
                    trends = self._fetch_trends(secid, beg)
                except Exception as e:
                    errors.append(f"{code} 分时数据获取失败: {e}")
                    continue

                day_trends = trends.get(pred_date, {})
                found_time, price = self.get_price_at_or_after(day_trends, "1450")

                if price:
                    price = round(price, 2)
                    trade["pred_price"] = price

                    # 尾盘买入模式：尾盘价就是买入价
                    mode = trade.get("mode") or "tail_buy_next_1030_sell"
                    if mode.startswith("tail"):
                        trade["buy_date"] = pred_date
                        trade["buy_price"] = price
                        trade["buy_time"] = "1450"

                    bp = trade.get("buy_price")
                    sp = trade.get("sell_price")
                    try:
                        bp = float(bp) if bp is not None and bp != "" else None
                        sp = float(sp) if sp is not None and sp != "" else None
                    except (TypeError, ValueError):
                        bp, sp = None, None
                    if bp and sp and bp > 0:
                        trade["pnl_pct"] = round((sp - bp) / bp * 100, 2)

                    updated += 1
                else:
                    errors.append(f"{code} 在 {pred_date} 无14:50之后价格")

            save_trades(self.trades)
            self.root.after(0, lambda: self._tail_done(updated, errors))

        threading.Thread(target=_fetch, daemon=True).start()

    def _tail_done(self, updated, errors):
        if hasattr(self, "tail_status"):
            self.tail_status.destroy()
        self.refresh()
        parts = [f"成功更新 {updated} 条尾盘价（14:50）"]
        if errors:
            detail = "\n".join(errors[:5])
            if len(errors) > 5:
                detail += f"\n... 还有 {len(errors)-5} 条"
            parts.append(f"\n失败:\n{detail}")
        messagebox.showinfo("刷新完成", "\n".join(parts))

    # ========== 选股预测 ==========

    def run_prediction(self):
        now = datetime.now()
        current_minutes = now.hour * 60 + now.minute

        # 交易窗口: 14:50-14:55
        window_start = 14 * 60 + 50  # 890
        window_end = 14 * 60 + 55    # 895

        if current_minutes < window_start:
            # 还没到14:50，自动等到14:50
            wait_seconds = (window_start - current_minutes) * 60 - now.second
            self.run_btn.config(state="disabled")
            self.pred_status.config(
                text=f"等待尾盘窗口... {wait_seconds//60}分{wait_seconds%60}秒后自动执行",
                foreground="blue")

            def _delayed_run():
                import time
                time.sleep(wait_seconds)
                self.root.after(0, self._exec_prediction)

            threading.Thread(target=_delayed_run, daemon=True).start()
            return

        if current_minutes > window_end:
            # 已经错过正式交易窗口：允许补跑测试。
            # 注意：选股打分仍依赖数据源当前可拿到的快照/日线数据，
            # 这里只会把最终入选股票的买入价尽量修正为今天14:50分时价。
            self.pred_status.config(
                text="已过14:55，进入补跑测试：会尝试使用今天14:50尾盘价",
                foreground="orange"
            )
            self._exec_prediction(force_tail_patch=True)
            return

        # 在窗口内，直接执行
        self._exec_prediction(force_tail_patch=False)

    def patch_picked_price_to_tail(self, picked, pred_date=None, target_time="1450"):
        """补跑测试用：把最终入选股票的价格修正为指定日期 target_time 的分时价。

        说明：
        - 默认 pred_date = 今天。
        - 默认 target_time = 14:50。
        - 如果没有精确 14:50，就取 14:50 之后最近一笔。
        - 这个方法只修正最终入选结果的 price，不会完整还原14:50时的全市场快照。
        """
        if pred_date is None:
            pred_date = datetime.now().strftime("%Y-%m-%d")

        patched = []
        errors = []

        for p in picked:
            code = str(p.get("code", "")).strip()
            if not code:
                patched.append(p)
                continue

            secid = self.secid_from_code(code)
            beg = pred_date.replace("-", "")

            try:
                trends = self._fetch_trends(secid, beg)
                day_trends = trends.get(pred_date, {})
                found_time, price = self.get_price_at_or_after(day_trends, target_time)

                if price:
                    p2 = dict(p)
                    p2["price"] = round(float(price), 2)
                    p2["tail_time"] = found_time
                    p2["price_source"] = f"{pred_date} {found_time[:2]}:{found_time[2:]}"
                    patched.append(p2)
                else:
                    patched.append(p)
                    errors.append(f"{code} 无 {pred_date} {target_time[:2]}:{target_time[2:]} 之后价格")
            except Exception as e:
                patched.append(p)
                errors.append(f"{code} 获取{target_time[:2]}:{target_time[2:]}价格失败: {e}")

        if errors:
            print("补跑测试：尾盘价修正失败：")
            for e in errors[:10]:
                print("  ", e)

        return patched

    def _exec_prediction(self, force_tail_patch=False):
        self.run_btn.config(state="disabled")
        self.pred_status.config(text="正在选股...", foreground="blue")

        def _run():
            try:
                strategy_name = self.strategy_var.get()
                if strategy_name == "overnight_v1":
                    from strategies.overnight_v1 import OvernightV1Strategy
                    st = OvernightV1Strategy()
                elif strategy_name == "overnight_v2":
                    from strategies.overnight_v2 import OvernightV2Strategy
                    st = OvernightV2Strategy()
                else:
                    from strategies.overnight_v2_3 import OvernightV23Strategy
                    st = OvernightV23Strategy()

                ds = self.get_ds()

                cash = float(self.cash_var.get())
                max_candidates = int(self.candidates_var.get())
                min_avg_amt = float(self.min_amt_var.get())

                idx_snap = ds.index_snapshot("1.000905")
                idx_k = ds.kline_daily("1.000905", limit=120)
                idx_feat = st.calc_index_features(idx_snap, idx_k)

                all_list = ds.fetch_universe(universe_mode="topAmount", topN=2000)
                pre = st.prefilter(all_list, limitGuard=9.2, maxCandidates=max_candidates)

                if not pre:
                    self.root.after(0, lambda: self._show_prediction([], idx_feat))
                    return

                results = []
                done = 0
                total = len(pre)
                errors = []

                for it in pre:
                    try:
                        k = ds.kline_daily(it["secid"], limit=80)
                        r = st.score_one(it, k, idx_feat, minAvgAmtYi=min_avg_amt)
                        if r is not None:
                            results.append(r)
                    except Exception as e:
                        errors.append(f"{it.get('code', it.get('secid', '?'))}: {e}")

                    done += 1
                    pct = done * 100 // total
                    self.root.after(
                        0,
                        lambda d=done, t=total, p=pct: self.pred_status.config(
                            text=f"打分中 {d}/{t} ({p}%)", foreground="blue"
                        )
                    )

                if hasattr(st, "apply_cross_sectional"):
                    results = st.apply_cross_sectional(results)
                results.sort(key=lambda x: x["score"], reverse=True)
                picked = st.pick_final(results, idx_feat, cash=cash) if hasattr(st, "pick_final") else results[:1]

                if force_tail_patch and picked:
                    today = datetime.now().strftime("%Y-%m-%d")
                    self.root.after(
                        0,
                        lambda: self.pred_status.config(
                            text="补跑测试：正在修正入选股票的14:50尾盘价...",
                            foreground="orange"
                        )
                    )
                    picked = self.patch_picked_price_to_tail(picked, pred_date=today, target_time="1450")
                    idx_feat = dict(idx_feat)
                    idx_feat["backfill_test"] = True

                if errors:
                    print("部分股票打分失败：")
                    for e in errors[:10]:
                        print("  ", e)

                self.root.after(0, lambda: self._show_prediction(picked, idx_feat))
            except Exception as e:
                self.root.after(0, lambda: self._pred_error(str(e)))

        threading.Thread(target=_run, daemon=True).start()

    def _show_prediction(self, picked, idx_feat):
        self.run_btn.config(state="normal")
        for item in self.pred_tree.get_children():
            self.pred_tree.delete(item)

        if not picked:
            mode = idx_feat.get("marketMode", "neutral")
            t = {"strong": 70, "neutral": 78, "weak": 999}.get(mode, 78)
            self.pred_status.config(text=f"无符合条件的股票（市场={mode}, 门槛≥{t}）", foreground="orange")
            return

        self.pred_results = picked
        self.pred_idx_feat = idx_feat

        for p in picked:
            pos = p.get("position", {})
            self.pred_tree.insert("", "end", values=(
                p["code"], p["name"], p.get("industry", "-"),
                f"¥{p['price']:.2f}", f"{p['score']:.1f}",
                f"¥{p['price']:.2f} × {pos.get('shares', 0)}股",
                pos.get("marketMode", "-"),
            ))

        mode = idx_feat.get("marketMode", "neutral")
        suffix = " | 补跑测试价=今日14:50" if idx_feat.get("backfill_test") else ""
        self.pred_status.config(
            text=f"选出 {len(picked)} 只 | 市场={mode} | 指数={idx_feat.get('name','')} {idx_feat.get('pct',0):.2f}%{suffix}",
            foreground="green")

    def _pred_error(self, msg):
        self.run_btn.config(state="normal")
        self.pred_status.config(text=f"错误: {msg}", foreground="red")

    def pred_to_trade(self):
        """把预测结果记入交易记录。

        新版默认交易逻辑：
        T日 14:50 左右选股并按尾盘价买入，T+1 交易日 10:30 卖出。
        """
        selected = self.pred_tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请先在预测结果中选中一行")
            return
        idx = self.pred_tree.index(selected[0])
        if not hasattr(self, "pred_results") or idx >= len(self.pred_results):
            return

        p = self.pred_results[idx]
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        sell_dt = self.next_workday(now)
        sell_date = sell_dt.strftime("%Y-%m-%d")

        tail_price = round(float(p["price"]), 2)

        trade = {
            "mode": "tail_buy_next_1030_sell",
            "pred_date": today,
            "code": p["code"],
            "name": p["name"],
            "industry": p.get("industry", "-"),
            "pred_price": tail_price,

            # 尾盘买入：买入日就是选股当天，买入价就是尾盘价
            "buy_date": today,
            "buy_time": "1450",
            "buy_price": tail_price,

            # 次一交易日 10:30 卖出
            "sell_date": sell_date,
            "sell_time": "1030",
            "sell_price": None,
            "pnl_pct": None,
        }

        self.trades.append(trade)
        save_trades(self.trades)
        self.refresh()
        messagebox.showinfo(
            "已添加",
            f"{p['code']} {p['name']}\n"
            f"尾盘买入价: ¥{tail_price:.2f}  评分: {p['score']:.1f}\n"
            f"买入日: {today}  买入时间: 14:50附近\n"
            f"卖出日: {sell_date}  卖出时间: 10:30附近\n"
            f"卖出后点『自动获取价格』填入卖出价并计算盈亏"
        )

    # ========== 交易记录管理 ==========

    def open_add_dialog(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("手动添加交易记录")
        dialog.geometry("440x430")

        fields = [
            ("选股日期", "pred_date"),
            ("代码", "code"),
            ("名称", "name"),
            ("行业", "industry"),
            ("尾盘买入价", "pred_price"),
            ("实际买入日", "buy_date"),
            ("买入时间", "buy_time"),
            ("买入价（留空=自动获取）", "buy_price"),
            ("卖出日", "sell_date"),
            ("卖出时间", "sell_time"),
            ("卖出价（留空=自动获取）", "sell_price"),
        ]

        entries = {}
        for i, (label, key) in enumerate(fields):
            ttk.Label(dialog, text=label).grid(row=i, column=0, sticky="e", padx=5, pady=3)
            entry = ttk.Entry(dialog, width=25)
            entry.grid(row=i, column=1, sticky="w", padx=5, pady=3)
            if key == "pred_date":
                entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
            elif key == "buy_time":
                entry.insert(0, "1450")
            elif key == "sell_time":
                entry.insert(0, "1030")
            entries[key] = entry

        def save():
            trade = {}
            for key, entry in entries.items():
                val = entry.get().strip()
                if key in ("pred_price", "buy_price", "sell_price"):
                    try:
                        val = float(val) if val else None
                    except ValueError:
                        messagebox.showerror("错误", f"{key} 必须是数字")
                        return
                trade[key] = val

            if not trade.get("code") or not trade.get("name"):
                messagebox.showerror("错误", "代码和名称必填")
                return

            trade["mode"] = trade.get("mode") or "tail_buy_next_1030_sell"
            trade["buy_time"] = trade.get("buy_time") or "1450"
            trade["sell_time"] = trade.get("sell_time") or "1030"

            bp = trade.get("buy_price")
            sp = trade.get("sell_price")
            if bp and sp and bp > 0:
                trade["pnl_pct"] = round((sp - bp) / bp * 100, 2)
            else:
                trade["pnl_pct"] = None

            self.trades.append(trade)
            save_trades(self.trades)
            self.refresh()
            dialog.destroy()

        ttk.Button(dialog, text="保存", command=save).grid(row=len(fields), column=0, columnspan=2, pady=10)

    def delete_selected(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请先选中一条记录")
            return
        if messagebox.askyesno("确认", "确定删除选中的记录？"):
            indices = sorted([self.tree.index(s) for s in selected], reverse=True)
            for i in indices:
                del self.trades[i]
            save_trades(self.trades)
            self.refresh()

    def on_double_click(self, event):
        selected = self.tree.selection()
        if not selected:
            return
        idx = self.tree.index(selected[0])
        trade = self.trades[idx]

        edit_win = tk.Toplevel(self.root)
        edit_win.title(f"编辑 - {trade.get('code')} {trade.get('name')}")
        edit_win.geometry("440x430")

        edit_entries = {}
        fields = [
            ("选股日期", "pred_date"),
            ("代码", "code"),
            ("名称", "name"),
            ("行业", "industry"),
            ("尾盘买入价", "pred_price"),
            ("实际买入日", "buy_date"),
            ("买入时间", "buy_time"),
            ("买入价", "buy_price"),
            ("卖出日", "sell_date"),
            ("卖出时间", "sell_time"),
            ("卖出价", "sell_price"),
        ]

        for i, (label, key) in enumerate(fields):
            ttk.Label(edit_win, text=label).grid(row=i, column=0, sticky="e", padx=5, pady=3)
            entry = ttk.Entry(edit_win, width=25)
            entry.grid(row=i, column=1, sticky="w", padx=5, pady=3)
            val = trade.get(key, "")
            if val is not None:
                entry.insert(0, str(val))
            edit_entries[key] = entry

        def save_edit():
            for key, entry in edit_entries.items():
                val = entry.get().strip()
                if key in ("pred_price", "buy_price", "sell_price"):
                    try:
                        val = float(val) if val else None
                    except ValueError:
                        messagebox.showerror("错误", f"{key} 必须是数字")
                        return
                trade[key] = val

            bp = trade.get("buy_price")
            sp = trade.get("sell_price")
            if bp and sp and bp > 0:
                trade["pnl_pct"] = round((sp - bp) / bp * 100, 2)
            else:
                trade["pnl_pct"] = None

            save_trades(self.trades)
            self.refresh()
            edit_win.destroy()

        ttk.Button(edit_win, text="保存", command=save_edit).grid(row=len(fields), column=0, columnspan=2, pady=10)

    def refresh(self):
        self.trades = load_trades()
        for item in self.tree.get_children():
            self.tree.delete(item)

        total_pnl = 0
        win_count = 0
        trade_count = 0

        for t in self.trades:
            pnl = t.get("pnl_pct")
            self.tree.insert("", "end", values=(
                t.get("pred_date", ""),
                t.get("code", ""),
                t.get("name", ""),
                t.get("industry", ""),
                format_price(t.get("pred_price")),
                t.get("buy_date", ""),
                t.get("buy_time", "1450"),
                format_price(t.get("buy_price")),
                t.get("sell_date", ""),
                t.get("sell_time", "1030"),
                format_price(t.get("sell_price")),
                format_pnl(pnl),
            ))

            if t.get("buy_price") and t.get("sell_price"):
                trade_count += 1
                if pnl is not None:
                    total_pnl += pnl
                    if pnl > 0:
                        win_count += 1

        stats = [f"总记录: {len(self.trades)}"]
        if trade_count > 0:
            stats += [
                f"已交易: {trade_count} 笔",
                f"盈利: {win_count} 笔",
                f"亏损: {trade_count - win_count} 笔",
                f"总盈亏: {total_pnl:+.2f}%",
                f"胜率: {win_count / trade_count * 100:.1f}%",
            ]
        self.stats_label.config(text="  |  ".join(stats))

    def export_csv(self):
        import csv
        csv_path = os.path.join(os.path.dirname(__file__), "trades.csv")
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["选股日期", "代码", "名称", "行业", "尾盘价", "买入日", "买入时间", "买入价", "卖出日", "卖出时间", "卖出价", "盈亏%"])
            for t in self.trades:
                writer.writerow([
                    t.get("pred_date", ""),
                    t.get("code", ""),
                    t.get("name", ""),
                    t.get("industry", ""),
                    t.get("pred_price", ""),
                    t.get("buy_date", ""),
                    t.get("buy_time", "1450"),
                    t.get("buy_price", ""),
                    t.get("sell_date", ""),
                    t.get("sell_time", "1030"),
                    t.get("sell_price", ""),
                    t.get("pnl_pct", ""),
                ])
        messagebox.showinfo("导出成功", f"已导出到:\n{csv_path}")


if __name__ == "__main__":
    root = tk.Tk()
    app = TradeApp(root)
    root.mainloop()
