# Deck Studio — tester quick start

## To start it (one time, done by Cam or IT)
1. Make sure `api_key.txt` sits next to `app.py` with just the API key in it.
2. Double-click `start_dashboard.bat` (Windows). A black window opens — leave it open.
3. In a browser go to **http://localhost:5000**

To let the designer use it from their own laptop on the same office wifi,
share Cam's machine IP instead (run `ipconfig`, use the IPv4 address):
e.g. `http://192.168.1.42:5000`

## What the designer does
1. **Pick a subject and unit number** at the top.
2. **Drag the whole unit of lesson files in at once** (Word, PDF, or text).
   Files show up in a list with a colour tag per type. Drop as many as you like.
3. *(Optional)* open **"Choose where images come from"** and paste a link to a
   GitHub image repo/folder — decks will pull pictures from there instead of
   the built-in library.
4. Click **Generate**. A progress track shows each stage
   (Reading → Sending → Writing → Building slides → Ready).
5. When it finishes: **Download all as a ZIP**, or grab decks one at a time.

## What changed in this version
- **Bulk upload is now solid.** Same-named files no longer overwrite each
  other; a whole unit uploads in one go; one bad/corrupt file is skipped and
  reported instead of killing the entire run.
- **New guided interface** — one clear path top to bottom, live progress,
  friendly results with counts (ready / needs-a-glance / failed).
- **Choose your image source** by pasting a link.
- **Download-all ZIP** instead of clicking every deck.

## If something looks off
The results panel always tells you what happened per file — if a deck is
missing, its reason (unreadable file, generation cut off, no template yet)
shows in the notes box. Send Cam a screenshot of that panel.
