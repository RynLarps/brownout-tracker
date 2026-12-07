# dumaguete brownout tracker

a plain page that shows when and where the next brownouts are in dumaguete (and the other NORECO II towns), plus a history of past ones by barangay.

**try it: [rynlarps.github.io/brownout-tracker](https://rynlarps.github.io/brownout-tracker/)**

i made this because i kept finding out about scheduled brownouts the morning they happened. NORECO II does post them, but as poster images, and the old ones disappear after a while. so i wanted one page where i can pick my barangay and see what's coming, and a history that doesn't go away.

## how it works

1. NORECO II posts its outage notices as images on its website: [power outage](https://www.noreco2.com.ph/power-outage) and [unplanned power outage](https://www.noreco2.com.ph/unplanned-power-outage).
2. twice a day (6 AM and 6 PM philippine time), a github action runs `scrape.py`. it grabs any poster it hasn't seen yet, reads the text with OCR (tesseract), and pulls out the dates, times and places.
3. everything goes into `data/outages.json`. old posters stay in there, so the history keeps growing even after NORECO II takes them down.
4. `index.html` just reads that file. no server, no database.

## the tricky parts

- **the posters are images, not text.** so i run OCR on them. they're cleanly typed so it works well, but it can still misread a word, which is why every entry links to the original poster. the poster is always the real notice.
- **which date is which.** each poster has the date it was posted at the top, then the actual outage dates in a table. so the first date = posted, every date after that starts a new outage, and the text until the next date is where it happens.
- **times get split.** on the scheduled posters OCR reads "8:30 A.M. -" on one line and "5:00 P.M." on the next, so i just take the first two times after each date.
- **finding barangays.** i match the text against the 30 barangays of dumaguete and the other NORECO II towns, as whole words. matching without word boundaries tagged "Daro" in places that had nothing to do with daro.
- **facebook.** NORECO II also posts on facebook, but scraping facebook is against its terms, so i only use their website.

## run it

```
brew install tesseract
python3 scrape.py
python3 -m http.server 8000
```

then open http://localhost:8000. on linux, use `sudo apt install tesseract-ocr` instead of brew. scrape.py only uses the python standard library, so there's nothing to pip install.

not affiliated with NORECO II. the script only checks two public pages twice a day and only downloads posters it hasn't seen. (github pauses scheduled actions on repos with no activity for 60 days, if that happens just run it once from the actions tab.)
