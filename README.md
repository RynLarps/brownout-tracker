# Dumaguete Brownout Tracker

A plain page that lists power outages posted by NORECO II (Negros Oriental II Electric Cooperative), with upcoming outages, past outages, and a filter by barangay or town.

## How it works

1. NORECO II posts outage notices as poster images on its website: [Power Outage](https://www.noreco2.com.ph/power-outage) and [Unplanned Power Outage](https://www.noreco2.com.ph/unplanned-power-outage).
2. Twice a day, a GitHub Action runs `scrape.py`. It finds posters it has not seen yet, reads them with OCR (tesseract), and saves the dates, times and places to `data/outages.json`.
3. `index.html` reads that file. Old posters stay in the file, so the history keeps growing even after NORECO II removes them.

The poster is always the official notice. OCR can misread a place, so each entry links to its poster.

## Run it yourself

```bash
brew install tesseract
python3 scrape.py
python3 -m http.server 8000
```

Then open http://localhost:8000.

## Notes

- Not affiliated with NORECO II. The script checks the two public pages twice a day and only downloads posters it has not seen.
- GitHub pauses scheduled Actions on repos with no activity for 60 days. If that happens, run the workflow once from the Actions tab.
