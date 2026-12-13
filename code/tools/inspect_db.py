import sqlite3, json, os, sys
from pathlib import Path

# ensure unicode output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "dataset"
DBS = [
    "ads.sqlite","case_scopes.sqlite","ad_limits.sqlite","delivery_report.sqlite",
    "outcome_reports.sqlite","secondary_reports.sqlite","ab_tests.sqlite","video_segment_metrics.sqlite"
]

def q(conn, sql, args=()):
    cur = conn.execute(sql, args)
    cols = [d[0] for d in cur.description] if cur.description else []
    rows = cur.fetchall()
    return cols, rows

def main():
    for name in DBS:
        path = DATASET / name
        print(f"\n=== {name} ===")
        if not path.exists():
            print("MISSING"); continue
        conn = sqlite3.connect(str(path))
        conn.row_factory = sqlite3.Row
        cols, tables = q(conn, "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        for (t,) in tables:
            print(f"\n-- table: {t}")
            _, cnt = q(conn, f"SELECT COUNT(*) FROM [{t}]")
            print(f"rows: {cnt[0][0]}")
            _, schema = q(conn, f"PRAGMA table_info([{t}])")
            for r in schema:
                # cid,name,type,notnull,dflt,pk
                print(f"  col: {r[1]} {r[2]} notnull={r[3]} pk={r[5]} default={r[4]}")
            cols2, sample = q(conn, f"SELECT * FROM [{t}] LIMIT 3")
            print(f"  sample_cols: {cols2}")
            for row in sample:
                d = {k: row[k] for k in cols2}
                # truncate long strings
                for k,v in d.items():
                    if isinstance(v,str) and len(v)>120:
                        d[k]=v[:120]+"..."
                print(f"  sample: {json.dumps(d, ensure_ascii=False)}")
        conn.close()

    # CSVs
    for name in ["marketing_requests.csv","sample_marketing_requests.csv","sample_output.csv"]:
        p = DATASET / name
        if p.exists():
            import csv
            with p.open('r', encoding='utf-8-sig', newline='') as f:
                r = csv.DictReader(f)
                rows = list(r)
            print(f"\n=== {name} ===")
            print(f"rows: {len(rows)}")
            print(f"cols: {list(rows[0].keys()) if rows else []}")
            if rows:
                s = dict(rows[0])
                for k,v in s.items():
                    if isinstance(v,str) and len(v)>160: s[k]=v[:160]+"..."
                print(f"sample0: {json.dumps(s, ensure_ascii=False)}")

if __name__ == '__main__':
    main()