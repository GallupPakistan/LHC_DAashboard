"""
Lahore cause list: website -> mahine-war Parquet.

    python scraper/update_lahore.py                  # website par maujood saare din (is hafte + aglay hafte)
    python scraper/update_lahore.py --excel 2026-12  # ek mahine ki Excel

Website purani lists hata deti hai, is liye har dafa poori window li jati hai: ek run miss ho to
agla run use pura kar deta hai. Jo data website se hat jaye woh yahan mehfooz rehta hai.
"""
import argparse
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

from lahore_parser import LayoutError, parse_page

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "lahore" / "cases"
LOG = ROOT / "data" / "lahore" / "update_log.csv"
URL = "https://data.lhc.gov.pk/dynamic/cause_list_regular_result.php"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "X-Requested-With": "XMLHttpRequest",
           "Referer": "https://data.lhc.gov.pk/case_management/regular_cause_list"}


def fetch(session, day):
    params = dict(weekDay=day.isoformat(), courtName="All Courts", color="All", location="All", bench="",
                  caseNumber="", lawyerCode="", lawyerName="", partyName="", lawyer_cnic="", lawyer_mobile="",
                  t=int(time.time() * 1000))
    error = None
    for attempt in range(4):
        try:
            r = session.get(URL, params=params, timeout=180)
            r.raise_for_status()
            r.encoding = "utf-8"
            return parse_page(r.text, day)
        except (requests.RequestException, LayoutError) as e:      # adhoora page bhi dobara maanga jata hai
            error = e
            time.sleep(5 * (attempt + 1))
    raise error


def merge(new, today):
    """(City, Date) ko naye data se badalta hai. Guzre hue din ka data kabhi kam nahi hota."""
    DATA.mkdir(parents=True, exist_ok=True)
    for month, part in new.groupby(new["Date"].dt.strftime("%Y-%m")):
        path = DATA / f"{month}.parquet"
        if path.exists():
            old = pd.read_parquet(path)
            had = old.groupby(["City", "Date"]).size()
            keep_old = {k for k, n in part.groupby(["City", "Date"]).size().items()
                        if k[1].date() < today and had.get(k, 0) > n}
            for c, d in sorted(keep_old, key=str):
                print(f"[KEEP] {c} {d:%Y-%m-%d}: website par ab kam cases hain, purana data rakha")
            part = part[~pd.MultiIndex.from_frame(part[["City", "Date"]]).isin(keep_old)] if keep_old else part
            fresh = set(part.groupby(["City", "Date"]).groups)
            stay = old[~pd.MultiIndex.from_frame(old[["City", "Date"]]).isin(fresh)] if fresh else old
            part = pd.concat([stay, part], ignore_index=True)
        part = part.sort_values(["Date", "City"], kind="stable").reset_index(drop=True)
        if path.exists() and part.equals(old):
            continue
        tmp = path.with_suffix(".tmp")
        part.to_parquet(tmp, compression="zstd", index=False)
        os.replace(tmp, path)
        print(f"[SAVE] {path.name}: {len(part):,} rows")


def write_log():
    counts = pd.concat(pd.read_parquet(p, columns=["City", "Date"]) for p in sorted(DATA.glob("*.parquet")))
    table = counts.groupby(["Date", "City"]).size().unstack(fill_value=0)
    days = pd.bdate_range(table.index.min(), table.index.max()).union(table.index)
    table = table.reindex(days, fill_value=0)
    table.index.name = "Date"
    table["Total"] = table.sum(axis=1)
    table.to_csv(LOG, date_format="%Y-%m-%d")
    return table


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--excel", metavar="YYYY-MM")
    a = ap.parse_args()
    if a.excel:
        out = ROOT / f"Lahore_{a.excel}.xlsx"
        pd.read_parquet(DATA / f"{a.excel}.parquet").to_excel(out, index=False)
        print("Excel ban gayi:", out)
        return 0

    today = (datetime.now(timezone.utc) + timedelta(hours=5)).date()        # PKT
    session = requests.Session()
    session.headers.update(HEADERS)
    frames, failed = [], []
    for n in range(-6, 12):
        day = today + timedelta(days=n)
        if day.weekday() == 6:
            continue
        try:
            df = fetch(session, day)
        except (requests.RequestException, LayoutError) as e:
            failed.append(day)
            print(f"[FAIL] {day}: {e}")
            if len(failed) >= 3 and not frames:
                break                                   # site band hai ya block kar rahi hai
            continue
        if len(df):
            frames.append(df)
            print(f"[OK]   {day}: " + ", ".join(f"{c} {k}" for c, k in df.groupby("City").size().items()))
        time.sleep(1)

    if frames:
        merge(pd.concat(frames, ignore_index=True), today)
        print("\nPichle dinon ki ginti (0 = data nahi):")
        print(write_log().tail(12).to_string())
    if failed:
        print(f"\n[ALERT] {len(failed)} din fail hue.")
        return 1
    if not frames:
        print("\n[ALERT] Kisi bhi din ka data nahi mila.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
