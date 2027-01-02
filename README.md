---
license: openrail
title: LHC Dashboard
sdk: streamlit
app_file: lhc.py
colorFrom: green
colorTo: green
sdk_version: 1.57.0
---
# Lahore High Court cause list: naya setup

```
lhc.py                       Streamlit dashboard
scraper/lahore_parser.py     website ke page ka parser
scraper/update_lahore.py     roz ka scraper
data/lahore/cases/           har mahine ki alag Parquet file
data/lahore/update_log.csv   kis din, kis shehar ki kitni rows hain (0 = data nahi)
run_daily.bat                roz PC par chalayein (website GitHub ko block karti hai)
```

```
pip install -r requirements.txt -r scraper/requirements.txt
python scraper/update_lahore.py                  # website par maujood saara data
python scraper/update_lahore.py --excel 2026-12  # ek mahine ki Excel
streamlit run lhc.py
```

- Website sirf is hafte aur aglay hafte ki lists rakhti hai. Purani dates wahan se wapas nahi mil saktin.
- Har page ki ginti website ki apni "Total Cases" se milayi jati hai; farq ho to data save nahi hota.
- `Is_Application`: CM/... jaisi applications, asal case `Main_Case_No` mein hai.
- `Sr_No` aur `Is_Connected` 2026 ke purane data mein khali hain, kyunke purana scraper inhein save nahi karta tha.
- `Remark_Group` (FC = Final Category waghera) purane code ki tashreeh hai, court se tasdeeq shuda nahi.
