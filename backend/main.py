from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel
from typing import Optional, List
import sqlite3
import os
import json
from datetime import datetime
import csv
import io
from fastapi.responses import StreamingResponse

app = FastAPI(title="3D耗材管理系统", version="1.0.0")

DB_PATH = os.environ.get("DB_PATH", "/data/filament.db")
FRONTEND_PATH = os.environ.get("FRONTEND_PATH", "/frontend")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    # 耗材库存表
    c.execute("""
        CREATE TABLE IF NOT EXISTS filaments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            brand TEXT,
            material TEXT NOT NULL,
            color TEXT NOT NULL,
            color_hex TEXT DEFAULT '#888888',
            diameter REAL DEFAULT 1.75,
            total_weight REAL NOT NULL,
            remaining_weight REAL NOT NULL,
            purchase_price REAL DEFAULT 0,
            purchase_date TEXT,
            spool_count INTEGER DEFAULT 1,
            storage_location TEXT,
            notes TEXT,
            min_alert_weight REAL DEFAULT 100,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 消耗记录表
    c.execute("""
        CREATE TABLE IF NOT EXISTS usage_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filament_id INTEGER NOT NULL,
            print_name TEXT,
            used_weight REAL NOT NULL,
            print_time_minutes INTEGER DEFAULT 0,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (filament_id) REFERENCES filaments(id)
        )
    """)

    # 耗材材质字典（预置）
    c.execute("""
        CREATE TABLE IF NOT EXISTS material_dict (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT
        )
    """)

    # 预置常用材质
    materials = [
        ("PLA", "聚乳酸，最常用，易打印"),
        ("ABS", "丙烯腈丁二烯苯乙烯，耐热性好"),
        ("PETG", "聚对苯二甲酸乙二醇酯，韧性好"),
        ("TPU", "热塑性聚氨酯，弹性材料"),
        ("ASA", "耐UV，户外使用"),
        ("Nylon", "尼龙，高强度"),
        ("PLA+", "增强PLA，强度更高"),
        ("SILK PLA", "丝绸光泽PLA"),
        ("Wood PLA", "木质纤维PLA"),
        ("Metal PLA", "金属粉末PLA"),
        ("Resin", "光固化树脂"),
        ("Carbon Fiber", "碳纤维增强"),
    ]
    for m in materials:
        c.execute("INSERT OR IGNORE INTO material_dict (name, description) VALUES (?, ?)", m)

    conn.commit()
    conn.close()


# ============ 数据模型 ============

class FilamentCreate(BaseModel):
    name: str
    brand: Optional[str] = ""
    material: str
    color: str
    color_hex: Optional[str] = "#888888"
    diameter: Optional[float] = 1.75
    total_weight: float
    remaining_weight: Optional[float] = None
    purchase_price: Optional[float] = 0
    purchase_date: Optional[str] = None
    spool_count: Optional[int] = 1
    storage_location: Optional[str] = ""
    notes: Optional[str] = ""
    min_alert_weight: Optional[float] = 100


class FilamentUpdate(BaseModel):
    name: Optional[str] = None
    brand: Optional[str] = None
    material: Optional[str] = None
    color: Optional[str] = None
    color_hex: Optional[str] = None
    diameter: Optional[float] = None
    total_weight: Optional[float] = None
    remaining_weight: Optional[float] = None
    purchase_price: Optional[float] = None
    purchase_date: Optional[str] = None
    spool_count: Optional[int] = None
    storage_location: Optional[str] = None
    notes: Optional[str] = None
    min_alert_weight: Optional[float] = None


class UsageLogCreate(BaseModel):
    filament_id: int
    print_name: Optional[str] = ""
    used_weight: float
    print_time_minutes: Optional[int] = 0
    notes: Optional[str] = ""


# ============ 耗材接口 ============

@app.get("/api/filaments")
def list_filaments(
    material: Optional[str] = None,
    color: Optional[str] = None,
    search: Optional[str] = None,
    low_stock: Optional[bool] = None,
    page: int = 1,
    page_size: int = 20
):
    conn = get_db()
    c = conn.cursor()
    query = "SELECT * FROM filaments WHERE 1=1"
    params = []
    if material:
        query += " AND material = ?"
        params.append(material)
    if color:
        query += " AND color LIKE ?"
        params.append(f"%{color}%")
    if search:
        query += " AND (name LIKE ? OR brand LIKE ? OR notes LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
    if low_stock:
        query += " AND remaining_weight <= min_alert_weight"

    # 总数
    count_query = query.replace("SELECT *", "SELECT COUNT(*)")
    c.execute(count_query, params)
    total = c.fetchone()[0]

    query += " ORDER BY updated_at DESC LIMIT ? OFFSET ?"
    params.extend([page_size, (page - 1) * page_size])
    c.execute(query, params)
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return {"total": total, "page": page, "page_size": page_size, "data": rows}


@app.get("/api/filaments/{fid}")
def get_filament(fid: int):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM filaments WHERE id = ?", (fid,))
    row = c.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="耗材不存在")
    return dict(row)


@app.post("/api/filaments")
def create_filament(data: FilamentCreate):
    conn = get_db()
    c = conn.cursor()
    remaining = data.remaining_weight if data.remaining_weight is not None else data.total_weight
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("""
        INSERT INTO filaments (name, brand, material, color, color_hex, diameter,
            total_weight, remaining_weight, purchase_price, purchase_date,
            spool_count, storage_location, notes, min_alert_weight, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (data.name, data.brand, data.material, data.color, data.color_hex,
          data.diameter, data.total_weight, remaining, data.purchase_price,
          data.purchase_date, data.spool_count, data.storage_location,
          data.notes, data.min_alert_weight, now, now))
    conn.commit()
    new_id = c.lastrowid
    conn.close()
    return {"id": new_id, "message": "创建成功"}


@app.put("/api/filaments/{fid}")
def update_filament(fid: int, data: FilamentUpdate):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM filaments WHERE id = ?", (fid,))
    if not c.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="耗材不存在")

    updates = {k: v for k, v in data.dict().items() if v is not None}
    updates["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    set_clause = ", ".join([f"{k} = ?" for k in updates])
    values = list(updates.values()) + [fid]
    c.execute(f"UPDATE filaments SET {set_clause} WHERE id = ?", values)
    conn.commit()
    conn.close()
    return {"message": "更新成功"}


@app.delete("/api/filaments/{fid}")
def delete_filament(fid: int):
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM usage_logs WHERE filament_id = ?", (fid,))
    c.execute("DELETE FROM filaments WHERE id = ?", (fid,))
    conn.commit()
    conn.close()
    return {"message": "删除成功"}


# ============ 消耗记录接口 ============

@app.get("/api/usage_logs")
def list_usage_logs(
    filament_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 20
):
    conn = get_db()
    c = conn.cursor()
    query = """
        SELECT ul.*, f.name as filament_name, f.material, f.color, f.color_hex
        FROM usage_logs ul
        LEFT JOIN filaments f ON ul.filament_id = f.id
        WHERE 1=1
    """
    params = []
    if filament_id:
        query += " AND ul.filament_id = ?"
        params.append(filament_id)

    count_q = "SELECT COUNT(*) FROM usage_logs ul WHERE 1=1"
    count_params = []
    if filament_id:
        count_q += " AND ul.filament_id = ?"
        count_params.append(filament_id)
    c.execute(count_q, count_params)
    total = c.fetchone()[0]

    query += " ORDER BY ul.created_at DESC LIMIT ? OFFSET ?"
    params.extend([page_size, (page - 1) * page_size])
    c.execute(query, params)
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return {"total": total, "page": page, "page_size": page_size, "data": rows}


@app.post("/api/usage_logs")
def create_usage_log(data: UsageLogCreate):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, remaining_weight FROM filaments WHERE id = ?", (data.filament_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="耗材不存在")

    remaining = row["remaining_weight"] - data.used_weight
    if remaining < 0:
        conn.close()
        raise HTTPException(status_code=400, detail=f"消耗量超出剩余量（剩余: {row['remaining_weight']}g）")

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("""
        INSERT INTO usage_logs (filament_id, print_name, used_weight, print_time_minutes, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (data.filament_id, data.print_name, data.used_weight,
          data.print_time_minutes, data.notes, now))
    c.execute("UPDATE filaments SET remaining_weight = ?, updated_at = ? WHERE id = ?",
              (remaining, now, data.filament_id))
    conn.commit()
    log_id = c.lastrowid
    conn.close()
    return {"id": log_id, "remaining_weight": remaining, "message": "记录成功"}


@app.delete("/api/usage_logs/{log_id}")
def delete_usage_log(log_id: int):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT filament_id, used_weight FROM usage_logs WHERE id = ?", (log_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="记录不存在")

    # 回滚耗材重量
    c.execute("UPDATE filaments SET remaining_weight = remaining_weight + ?, updated_at = ? WHERE id = ?",
              (row["used_weight"], datetime.now().strftime("%Y-%m-%d %H:%M:%S"), row["filament_id"]))
    c.execute("DELETE FROM usage_logs WHERE id = ?", (log_id,))
    conn.commit()
    conn.close()
    return {"message": "删除成功，耗材重量已回滚"}


# ============ 统计接口 ============

@app.get("/api/stats/overview")
def stats_overview():
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT COUNT(*) as total FROM filaments")
    total_spools = c.fetchone()["total"]

    c.execute("SELECT SUM(remaining_weight) as total FROM filaments")
    total_remaining = c.fetchone()["total"] or 0

    c.execute("SELECT COUNT(*) as cnt FROM filaments WHERE remaining_weight <= min_alert_weight")
    low_stock_count = c.fetchone()["cnt"]

    c.execute("SELECT SUM(used_weight) as total FROM usage_logs")
    total_used = c.fetchone()["total"] or 0

    c.execute("SELECT COUNT(*) as cnt FROM usage_logs")
    total_prints = c.fetchone()["cnt"]

    conn.close()
    return {
        "total_spools": total_spools,
        "total_remaining_g": round(total_remaining, 1),
        "low_stock_count": low_stock_count,
        "total_used_g": round(total_used, 1),
        "total_prints": total_prints
    }


@app.get("/api/stats/by_material")
def stats_by_material():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT material,
               COUNT(*) as spool_count,
               SUM(remaining_weight) as remaining,
               SUM(total_weight) as total
        FROM filaments
        GROUP BY material
        ORDER BY remaining DESC
    """)
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


@app.get("/api/stats/by_color")
def stats_by_color():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT color, color_hex,
               COUNT(*) as spool_count,
               SUM(remaining_weight) as remaining
        FROM filaments
        GROUP BY color
        ORDER BY remaining DESC
    """)
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


@app.get("/api/stats/usage_trend")
def stats_usage_trend(days: int = 30):
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT date(created_at) as date, SUM(used_weight) as used, COUNT(*) as count
        FROM usage_logs
        WHERE created_at >= date('now', ?)
        GROUP BY date(created_at)
        ORDER BY date ASC
    """, (f"-{days} days",))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


@app.get("/api/stats/top_used")
def stats_top_used(limit: int = 10):
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT f.id, f.name, f.material, f.color, f.color_hex,
               SUM(ul.used_weight) as total_used,
               COUNT(ul.id) as print_count
        FROM filaments f
        LEFT JOIN usage_logs ul ON f.id = ul.filament_id
        GROUP BY f.id
        ORDER BY total_used DESC
        LIMIT ?
    """, (limit,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


# ============ 材质字典 ============

@app.get("/api/materials")
def list_materials():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM material_dict ORDER BY name")
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


# ============ 数据导出 ============

@app.get("/api/export/filaments")
def export_filaments():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM filaments ORDER BY id")
    rows = c.fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "名称", "品牌", "材质", "颜色", "颜色代码", "直径(mm)",
                     "总重(g)", "剩余(g)", "单价(元)", "购买日期", "线轴数",
                     "存放位置", "备注", "预警重量(g)", "创建时间"])
    for r in rows:
        writer.writerow([
            r["id"], r["name"], r["brand"], r["material"], r["color"],
            r["color_hex"], r["diameter"], r["total_weight"], r["remaining_weight"],
            r["purchase_price"], r["purchase_date"], r["spool_count"],
            r["storage_location"], r["notes"], r["min_alert_weight"], r["created_at"]
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=filaments.csv"}
    )


# ============ 低库存预警 ============

@app.get("/api/alerts/low_stock")
def get_low_stock():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT *, (remaining_weight / min_alert_weight * 100) as stock_percent
        FROM filaments
        WHERE remaining_weight <= min_alert_weight
        ORDER BY stock_percent ASC
    """)
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


# ============ 静态文件 ============

@app.get("/", response_class=HTMLResponse)
def root():
    index_path = os.path.join(FRONTEND_PATH, "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>3D耗材管理系统</h1><p>前端文件未找到</p>"


if os.path.exists(FRONTEND_PATH):
    app.mount("/static", StaticFiles(directory=FRONTEND_PATH), name="static")


# ============ 启动初始化 ============

@app.on_event("startup")
def startup():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    init_db()
    print(f"数据库初始化完成: {DB_PATH}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
