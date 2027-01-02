"""Lahore High Court regular cause list: HTML parser aur data ki safai."""
import re
from datetime import datetime

import pandas as pd
from bs4 import BeautifulSoup

LEGENDS = {"#ff0000": "Old Cause List", "#ffff00": "Regular Cause List", "#90ee90": "Stay Matters",
           "#ffb6c1": "Part-heard Cases", "#ffdab9": "Judgement Reserved Cases"}

COLUMNS = ["City", "Date", "Judges", "Judge_Count", "Bench_Type", "Court", "List_Type", "Sr_No",
           "Is_Connected", "Case_No", "Main_Case_No", "Is_Application", "Category", "Category_Group",
           "Title", "Petitioner", "Respondent", "Lawyers", "Remarks", "Remark_Group"]

# Ek hi judge ke mukhtalif likhe hue naam
JUDGE_ALIASES = {"Mr. Justice Tariq Mehmood Bajwa": "Mr. Justice Tariq Mahmood Bajwa",
                 "Mr. Justice Muhammad Ajmal Khan Zahid": "Mr. Justice Muhammad Ajmal Zahid",
                 "Justice Shireen Imran": "Justice Ms. Shireen Imran"}
TOTAL_RE = re.compile(r"Total Cases\s*<b>\s*\((\d+)\)", re.I)


class LayoutError(Exception):
    """Website ka design badal gaya ya page adhoora aaya."""


def ws(text):
    return re.sub(r"\s+", " ", str(text)).strip()


def clean_judge(name):
    name = re.sub(r"^Senior Puisne Judge\s+", "", ws(name))
    return JUDGE_ALIASES.get(name, name)


def split_lawyers(text):
    """Wakeel <br>, AND ya [code] se alag hote hain; site kabhi do naam bina space ke jor deti hai."""
    text = re.sub(r"\[\d+\]", "\n", str(text))
    text = re.sub(r"\sAND\s", "\n", text)
    text = re.sub(r"\s\.(?=\S)", "\n", text)                 # "Alvi .Syed"
    text = re.sub(r"(?<=[a-z])(?=[A-Z][a-zA-Z.]*(?:\s|$))", "\n", text)    # "UsmanSheikh Qasim"
    text = re.sub(r"(?<=[A-Z]{2})(?=[A-Z][a-z]{2})", "\n", text)            # "HUSSAINMuhammad"
    names = (ws(n).rstrip(" .,") for n in text.split("\n"))
    return "; ".join(dict.fromkeys(n for n in names if len(n) > 1))


def split_title(title):
    parts = re.split(r"\s+(?i:vs\.?|v/s|versus)\s+|\s*Vs\.?\s*(?=[A-Z])|(?<=\))VS\s+", title, maxsplit=1)
    return (parts[0].strip(), parts[1].strip()) if len(parts) == 2 else (title, "")


def main_case(case_no):
    """CM/1/70895/26 -> (70895/26, True);  [12-17] in [4425-11] -> ([4425-11], True)"""
    m = re.search(r"\]\s*in\s*(\[.+\])\s*$", case_no)
    if m:
        return m.group(1), True
    m = re.match(r"^CM/[^/]+/(.+)$", case_no)
    return (m.group(1), True) if m else (case_no, False)


def category_group(c):
    c = str(c).split(" - ")[0].strip()
    for prefixes, group in [(("Writ",), "Writ Petition"), (("Civil",), "Civil"), (("Crl", "Criminal"), "Criminal"),
                            (("Tax", "ITR (", "STR (", "C.Ref. ("), "Tax / Revenue"), (("ICA", "I.C.A"), "ICA"),
                            (("Commercial", "C.O."), "Commercial"),
                            (("RFA", "Regular First Appeal", "First Appeal"), "First Appeal"),
                            (("Murder",), "Murder Ref.")]:
        if c.startswith(prefixes):
            return group
    return "Misc / Others"


def remark_group(x):
    r = ws(x).upper()
    if not r: return "Not Specified"
    if r.startswith("FC") or r == "AUTO": return "Final Category (FC)"
    if "STAY" in r: return "Stay Order"
    if r.startswith("SOC") or r == "SC": return "Show Cause"
    if "PART" in r: return "Part-Heard"
    if r in ("DR", "DAILY ROSTER"): return "Daily Roster"
    if r in ("D", "D*", "D:"): return "Disposal (D)"
    if r.startswith("RPFC"): return "RP + Final Category"
    if r.startswith("RFC"): return "Returned for Compliance"
    if r.startswith("RP"): return "Returned / Adjourned (RP)"
    return {"NOMINATED": "Nominated Case", "LIFE": "Life Imprisonment Matter", "DEH": "Death / Extreme Hardship",
            "DE.H": "Death / Extreme Hardship", "E.H": "Death / Extreme Hardship", "LIMITATION": "Limitation Matter",
            "WARRANTS": "Warrants Issued", "COMPROMISE": "Compromise", "COMROMISE": "Compromise",
            "RESTORATION": "Restoration", "CITATION": "Citation", "OFFICE REPORT": "Office Report"}.get(r, "Other Notation")


def finish(df):
    """Mushtarka safai: naye scrape aur purane data dono ke liye."""
    def each(col, fn):                                 # har alag value par sirf ek dafa
        return df[col].map({v: fn(v) for v in df[col].unique()})
    for c in ("Category", "Title", "Case_No", "Court", "Remarks"):
        df[c] = each(c, ws)
    df["Bench_Type"] = df["Bench_Type"].replace({"Divisional Bench": "Division Bench"})
    df["Judge_Count"] = each("Judges", lambda v: v.count(" & ") + 1).astype("int64")
    df["Lawyers"] = each("Lawyers", split_lawyers)
    mc = {v: main_case(v) for v in df["Case_No"].unique()}
    df["Main_Case_No"] = df["Case_No"].map(lambda v: mc[v][0])
    df["Is_Application"] = df["Case_No"].map(lambda v: mc[v][1]).astype(bool)
    tt = {v: split_title(v) for v in df["Title"].unique()}
    df["Petitioner"] = df["Title"].map(lambda v: tt[v][0])
    df["Respondent"] = df["Title"].map(lambda v: tt[v][1])
    df["Category_Group"] = each("Category", category_group)
    df["Remark_Group"] = each("Remarks", remark_group)
    df["Date"] = pd.to_datetime(df["Date"]).astype("datetime64[us]")
    df["Sr_No"] = df["Sr_No"].astype("Int64")
    df["Is_Connected"] = df["Is_Connected"].astype("boolean")
    return df[COLUMNS].reset_index(drop=True)


def parse_bench(th):
    lines = [ws(x) for x in th.get_text("\n").split("\n") if ws(x)]
    day = datetime.strptime(lines[0], "%d-%m-%Y")
    bench, _, rest = lines[1].partition("Regular Cause List")
    city = rest.strip(" []") or "Lahore"
    # Court blocks ke naam bhi judges par hain ("[ Justice A.S. Salam Block - Court 9 ]"), unhein judge na samjhein
    is_court = lambda x: x.startswith("[") or x.startswith("Court")
    judges = [clean_judge(x) for x in lines[2:] if "Justice" in x and not is_court(x)]
    court = next((x for x in lines[2:] if is_court(x)), "")
    if not judges:
        raise LayoutError(f"Bench mein judge nahi mila: {lines}")
    return dict(Date=day, City=city, Bench_Type=bench.strip(), Judges=" & ".join(judges), Court=court)


def parse_page(html, day):
    """Ek din ka page -> DataFrame. Page par likhi 'Total Cases' se ginti na mile to LayoutError."""
    m = TOTAL_RE.search(html)
    if not m:
        raise LayoutError("'Total Cases' nahi mila")
    total, rows, bench, serial = int(m.group(1)), [], None, None
    for el in BeautifulSoup(html, "html.parser").find_all(["table", "tr"]):
        if el.name == "table":
            if el.get("align") == "center" and el.find("th"):
                bench = parse_bench(el.find("th"))
                serial = None
                if bench["Date"].date() != day:
                    raise LayoutError(f"{day} maanga, page par {bench['Date'].date()} hai")
            continue
        td = el.find_all("td", recursive=False)
        if not el.get("bgcolor") or len(td) != 6:
            continue
        if bench is None:
            raise LayoutError("Bench ki heading se pehle case aa gaya")
        seq, cat, case, title, lawyer, remarks = (x.get_text("\n") for x in td)
        seq = ws(seq)
        if seq.isdigit():
            serial = int(seq)
        rows.append({**bench, "List_Type": LEGENDS.get(el["bgcolor"].lower(), "Unknown"), "Sr_No": serial,
                     "Is_Connected": not seq.isdigit(), "Case_No": case, "Category": cat, "Title": title,
                     "Lawyers": lawyer, "Remarks": remarks})
    if len(rows) != total:
        raise LayoutError(f"Website {total} cases keh rahi hai, mile {len(rows)}")
    return finish(pd.DataFrame(rows)) if rows else pd.DataFrame(columns=COLUMNS)
