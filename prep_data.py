"""
prep_data.py -- combined_data.xlsx -> combined_data.parquet (fast + low memory)

Chalane ka tareeqa (scraper chalne ke baad, ya jab bhi xlsx update ho):
    python prep_data.py
Phir combined_data.parquet ko bhi git mein commit/push karein.
"""
import pandas as pd

XLSX = "combined_data.xlsx"
PARQUET = "combined_data.parquet"

# Dashboard mein use nahi hone wale columns -- memory bachane ke liye drop
DROP_COLS = ["Source_File", "File_Order", "Original_Row_No", "Sr_No", "Seq#"]

# Kam unique values wale text columns -> category (memory ~4x kam)
CAT_COLS = ["Hearing Day", "Bench Type", "Justice", "Court", "Court Location",
            "Legends", "Category", "Remarks", "YearMonth", "Cat_Group",
            "Remark_Group", "Justice_Short"]


def build(df: pd.DataFrame) -> pd.DataFrame:
    df = df.drop(columns=[c for c in DROP_COLS if c in df.columns])

    # Parse hearing date
    df["Hearing Date"] = pd.to_datetime(df["Hearing Date"], dayfirst=True, errors="coerce")
    df["YearMonth"] = df["Hearing Date"].dt.to_period("M").astype(str)

    # Clean up category groups
    df["Cat_Group"] = df["Category"].str.split(" - ").str[0].str.strip()
    df["Cat_Group"] = df["Cat_Group"].apply(lambda x:
        "Writ Petition"  if str(x).startswith("Writ") else
        "Civil"          if str(x).startswith("Civil") else
        "Criminal"       if str(x).startswith("Crl") or str(x).startswith("Criminal") else
        "Tax / Revenue"  if str(x).startswith("Tax") or str(x) in ["ITR (Income Tax Reference)", "STR (Sales Tax Reference)", "C.Ref. (Customs Reference)"] else
        "ICA"            if str(x).startswith("ICA") or str(x).startswith("I.C.A") else
        "Commercial"     if str(x).startswith("Commercial") or str(x).startswith("C.O.") else
        "First Appeal"   if str(x).startswith("RFA") or str(x).startswith("Regular First Appeal") or str(x).startswith("First Appeal") else
        "Murder Ref."    if str(x).startswith("Murder") else
        "Misc / Others"  if str(x) in ["PLA-Others", "Execution First Appeal", "Execution Application",
                                         "Review Application(Writ-Civil)-Others", "PSLA-Against Acquittal-PPC"] else
        "Misc / Others"
    )

    # Clean remarks - fully decoded
    def map_remark(x):
        raw = str(x).strip().upper() if pd.notna(x) else ""
        if raw == "" or raw == "NAN":               return "Not Specified"
        if raw.startswith("FC") or raw == "AUTO":   return "Final Category (FC)"
        if "STAY" in raw:                           return "Stay Order"
        if raw.startswith("SOC") or raw == "SC":    return "Show Cause"
        if "PART" in raw:                           return "Part-Heard"
        if raw in ["DR", "DAILY ROSTER"]:           return "Daily Roster"
        if raw == "D" or raw == "D*" or raw == "D:": return "Disposal (D)"
        if raw.startswith("RPFC"):                  return "RP + Final Category"
        if raw.startswith("RFC"):                   return "Returned for Compliance"
        if raw.startswith("RP"):                    return "Returned / Adjourned (RP)"
        if raw == "NOMINATED":                      return "Nominated Case"
        if raw == "LIFE":                           return "Life Imprisonment Matter"
        if raw in ["DEH", "DE.H", "E.H"]:          return "Death / Extreme Hardship"
        if raw == "LIMITATION":                     return "Limitation Matter"
        if raw == "WARRANTS":                       return "Warrants Issued"
        if raw in ["COMPROMISE", "COMROMISE"]:      return "Compromise"
        if raw == "RESTORATION":                    return "Restoration"
        if raw == "CITATION":                       return "Citation"
        if raw == "OFFICE REPORT":                  return "Office Report"
        return "Other Notation"

    df["Remark_Group"] = df["Remarks"].apply(map_remark)

    # Extract short justice name
    df["Justice_Short"] = df["Justice"].str.extract(r"Mr\. Justice (.+?) \|")[0]
    df["Justice_Short"] = df["Justice_Short"].fillna(df["Justice"].str[:40])

    # Lawyer count per case

    for c in CAT_COLS:
        if c in df.columns:
            df[c] = df[c].astype("category")
    return df


if __name__ == "__main__":
    raw = pd.read_excel(XLSX)
    out = build(raw)
    out.to_parquet(PARQUET, compression="zstd", index=False)
    print(f"Done: {len(out):,} rows -> {PARQUET}")
