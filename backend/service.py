"""Local import, policy validation and result export. No uploaded dataset is persisted."""

from __future__ import annotations

import csv
import math
import re
import sqlite3
from base64 import b64encode
from dataclasses import asdict
from datetime import date, datetime, time
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from zipfile import ZipFile

import numpy as np
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from backend.core.archive import decode
from backend.core.language import compile_policy
from backend.core.storage import columns, plan_blocks, store_archive
from backend.native import AlertSafe
from backend.paths import CLASSROOM as SAMPLE

RUN_LOCK = Lock()
STEPS = (5, 10, 15, 30, 60)


def encode(b):
    return b64encode(b).decode("ascii")


def grid(step):
    return [f"{t//60:02}:{t%60:02}" for t in range(0, 1440, step)]


def fmt(v):
    if isinstance(v, time):
        return v.strftime("%H:%M")
    if isinstance(v, (date, datetime)):
        return v.strftime("%Y-%m-%d")
    return str(v if v is not None else "").strip()


def clean_name(v):
    name = fmt(v)
    if not name or len(name) > 65 or name[0] in "=+-@" or any(ord(c) < 32 for c in name):
        raise ValueError("请使用 1 至 65 个字符的测点名，开头不能是公式符号。")
    return name


def numeric(v):
    try:
        if isinstance(v, bool):
            raise ValueError
        a = float(v)
        if not math.isfinite(a) or abs(a) > 1000000 or not a.is_integer():
            raise ValueError
        return int(a)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("读数应为 ±1,000,000 范围内的整数，不能留空。") from None


def parse_rows(rows):
    it = iter(rows)
    title = [fmt(v).lower() for v in next(it, [])]
    long = title in (["hall", "date", "time", "value"], ["测点", "日期", "时间", "数值"])
    if not long and title[:2] not in (["hall", "date"], ["测点", "日期"]):
        raise ValueError("表头不匹配，请下载模板。支持长表或以 hall,date 开头的宽表。")
    step = None if long else next((s for s in STEPS if title[2:] == grid(s)), None)
    if not long and not step:
        raise ValueError("列名要从 00:00 开始，按 5、10、15、30 或 60 分钟等间隔排满一天。")
    data = {}
    for i, row in enumerate(it, 2):
        if i > 300001:
            raise ValueError("单次最多读取 30 万行。")
        if not any(v is not None and v != "" for v in row):
            continue
        try:
            if len(row) != len(title):
                raise ValueError("列数与表头不符。")
            hall = clean_name(row[0])
            day = date.fromisoformat(fmt(row[1])).isoformat()
            rooms = data.setdefault(day, {})
            if long:
                stamp = fmt(row[2])
                if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", stamp):
                    raise ValueError("时间应为 HH:MM。")
                dic = rooms.setdefault(hall, {})
                if stamp in dic:
                    raise ValueError("同一测点有重复时刻。")
                dic[stamp] = numeric(row[3])
            else:
                if hall in rooms:
                    raise ValueError("该日的测点重复。")
                rooms[hall] = [numeric(v) for v in row[2:]]
        except ValueError as exc:
            raise ValueError(f"第 {i} 行 · {exc}") from None
    if not data:
        raise ValueError("文件中没有可用数据。")
    if long:
        for day, rooms in data.items():
            for hall, values in rooms.items():
                if not step:
                    step = next((s for s in STEPS if sorted(values) == grid(s)), None)
                if not step or sorted(values) != grid(step):
                    raise ValueError(
                        f"{day} · {hall} 数据不完整或采样间隔不一致。请提交完整自然日。"
                    )
                rooms[hall] = [values[t] for t in grid(step)]
    return {"step": step, "data": data}


def import_data(fname, b):
    if fname.lower().endswith(".csv"):
        try:
            raw = b.decode("utf-8-sig")
        except UnicodeDecodeError:
            raw = b.decode("gb18030")
        return parse_rows(csv.reader(StringIO(raw)))
    if not fname.lower().endswith(".xlsx"):
        raise ValueError("请选择 CSV 或 XLSX 文件。")
    with ZipFile(BytesIO(b)) as z:
        if sum(o.file_size for o in z.infolist()) > 60000000:
            raise ValueError("工作簿过大，请按日期拆分。")
    wb = load_workbook(BytesIO(b), read_only=True, data_only=True, keep_links=False)
    try:
        ws = wb.worksheets[0]
        if (ws.max_column or 0) > 290:
            raise ValueError("工作表列数过多，请使用导入模板。")
        return parse_rows(ws.iter_rows(values_only=True))
    finally:
        wb.close()


def sheet_bytes(head, rows, title):
    wb = Workbook()
    sheet = wb.active
    sheet.title = title
    sheet.append(head)
    for cell in sheet[1]:
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = PatternFill("solid", fgColor="116962")
        sheet.column_dimensions[get_column_letter(cell.column)].width = max(len(cell.value) + 7, 17)
    sheet.freeze_panes = "D2"
    for r in rows:
        sheet.append(r)
    sheet.auto_filter.ref = sheet.dimensions
    stream = BytesIO()
    wb.save(stream)
    return stream.getvalue()


def template():
    with SAMPLE.open(encoding="utf8", newline="") as f:
        it = csv.reader(f)
        ts = next(it)[2:]
        rows = [
            [r[0], r[1], t, int(v)] for r in it if r[1] == "2024-07-11" for t, v in zip(ts, r[2:])
        ]
    return sheet_bytes(["hall", "date", "time", "value"], rows, "输入数据")


def parse_spec(source):
    if not isinstance(source, str) or len(source) > 5000:
        raise ValueError("规则文本不符合要求。")
    try:
        return compile_policy(source)
    except ValueError as e:
        msg = str(e)
        messages = {
            "window must be a positive multiple of the grid within a day": "统计窗口应为采样间隔的整数倍，且不超过一天。",
            "duplicate rule or limit outside ±1000000": "检查是否重名或阈值超出 ±1,000,000。",
            "budget outside 1 to 65535 bytes": "预算须在 1 至 65535 字节之间。",
            "this planner supports 1 to 4 rules": "请保留 1 至 4 条规则。",
        }
        for eng, cn in messages.items():
            msg = msg.replace(eng, cn)
        raise ValueError("规则未通过校验 · " + msg) from None


def run_job(payload):
    spec = payload["source"]
    plan = parse_spec(spec)
    day = date.fromisoformat(payload["day"]).isoformat()
    measures = payload["rooms"]
    if not isinstance(measures, dict) or not 1 <= len(measures) <= 32:
        raise ValueError("一个归档任务可选择 1 至 32 个测点。")
    rooms = {}
    for k, v in sorted(measures.items()):
        if not isinstance(v, list) or len(v) != plan.n:
            raise ValueError("数据的采样间隔与规则 grid 不一致。")
        rooms[clean_name(k)] = np.array([numeric(a) for a in v], np.float64)
    if len(rooms) != len(measures):
        raise ValueError("存在重复测点。")
    with RUN_LOCK, TemporaryDirectory(prefix="eventsample-") as folder:
        backend = AlertSafe()
        try:
            blocks, offers = plan_blocks(plan, rooms, day, backend)
        except ValueError as e:
            m = re.search("Best size found (\\d+)", str(e))
            if m:
                raise ValueError(
                    f"当前预算过低。候选方案至少需要 {m[1]} B，请调整预算或放宽读取要求。"
                ) from None
            raise ValueError("没有找到满足约束的归档方案，请检查误差上限与规则。") from None
        path = Path(folder) / "archive.sqlite"
        store_archive(spec, blocks, path)
        db = sqlite3.connect(path)
        try:
            saved = db.execute("select hall,packet from history").fetchall()
        finally:
            db.close()
        stats = []
        rows = []
        head = ["hall", "date", "time", "original", "restored", "error"] + [
            p + r.name for p in ("raw_", "curve_", "answer_") for r in plan.rules
        ]
        for hall, packet in saved:
            offer = offers[list(rooms).index(hall)]
            x = rooms[hall]
            z, flags = decode(plan, packet, backend)
            truth = plan.labels(x)
            curve = plan.labels(z)
            if not np.array_equal(truth, flags):
                raise RuntimeError("回读规则不匹配，已停止导出。")
            for j, t in enumerate(columns(plan)):
                rows.append(
                    [
                        hall,
                        day,
                        t,
                        int(x[j]),
                        float(z[j]),
                        float(z[j] - x[j]),
                        *[int(b) for a in (truth, curve, flags) for b in a[:, j]],
                    ]
                )
            stats.append(
                dict(
                    name=hall,
                    original=x.tolist(),
                    restored=z.tolist(),
                    curve=curve.astype(int).tolist(),
                    truth=truth.astype(int).tolist(),
                    answer=flags.astype(int).tolist(),
                    routes=offer.route(),
                    bytes=len(packet),
                    rmse=float(np.sqrt(((x - z) ** 2).mean())),
                    encoder=offer.curve.desc,
                )
            )
        stream = StringIO(newline="")
        csv.writer(stream).writerows([head, *rows])
        return dict(
            plan=asdict(plan),
            day=day,
            source=spec,
            stats=stats,
            sqlite=encode(path.read_bytes()),
            csv=encode(stream.getvalue().encode("utf-8-sig")),
            xlsx=encode(sheet_bytes(head, rows, "归档核验")),
        )
