# EVE Dataset Manager

EVE is a beginner-friendly Windows desktop workstation for building a neutral master image dataset, then exporting independent copies for different training workflows.

Its workflow is **Collect → Review → Filter → Caption → Inspect → Export**.

## What works in this first stable build

- Dataset project creation, opening, renaming, and guarded deletion
- Openverse web image search with openly licensed source, creator, license, tags, and landing-page metadata
- Google Programmable Image Search for existing Custom Search JSON API customers, including pagination and optional automatic query broadening
- Browser-assisted Google or Bing image search, with no API key required
- Specific webpage/gallery collection with `robots.txt` checks, same-site crawling, request pacing, pause/resume, and safety limits
- Wikimedia Commons search with its required operator contact identifier
- Recursive local-folder import with preserved source details
- Exact and perceptual near-duplicate detection, corrupt-file validation, resolution/aspect checks, and blur/watermark review flags
- Thumbnail browser with search, filtering, multi-selection, review states, preview, metadata, caption editing, opening, renaming, and deletion
- Sidecar caption files and bulk caption editing
- Dataset statistics, resolution/format reports, and a heuristic diversity summary
- Non-destructive export copies in Universal, DDPM, Flow Matching, APVD, LoRA, DreamBooth, and Custom presets
- PNG, JPG/JPEG, WEBP, BMP, and original-format export; resize controls and safe transparency flattening for JPEG
- Persistent settings and structured JSON master metadata
- Responsive background workers for import, filtering, and export

Semantic reference filtering is available through a lazy-loaded local CLIP backend. Web collection itself does not require an AI model.

## Web collection

- **Openverse web image search** is the default. It searches openly licensed media and can filter for commercial use or modification rights. Openverse notes that license information should still be verified at the linked source before publishing or training commercially.
- **Google Programmable Search** provides broader general-web image results for users who already have a Custom Search JSON API account. Add the API key and Search Engine ID under **Settings → Web Collection**. The key is encrypted with Windows Data Protection and is never written into projects or logs. Google limits each exact query to 100 results in pages of 10; EVE can issue related query variants for larger targets and deduplicates the combined results. EVE confirms the estimated quota use before starting.
- **Browser image search (no API)** opens a visible local Chrome session for Google or Bing, scrolls results, and collects image links that have loaded in that browser. It has no API cost or API-result limit. It is less reliable than an official API: search-page changes, rate limits, or a verification page can stop it. EVE does not bypass challenges; complete any normal verification yourself in the visible browser window, or stop the run. Captions and licensing metadata are limited, so review the results before using them.
- **Wikimedia Commons search** uses Wikimedia's documented API. Wikimedia requires automated clients to include operator contact information; add an email address, website, or Wikimedia username under **Settings → Web Collection**.
- **Specific webpage / gallery URL** reads normal image markup and optional same-site gallery links. It honors `robots.txt`, uses a polite delay, limits page/file size, and never attempts to bypass logins, blocks, or access controls.

The collector target is a hard limit on how many new image records are added in one run. Accepted, Uncertain, and Rejected downloads all count toward that limit; failed URLs and skipped exact duplicates do not. This prevents a request for 500 images from quietly growing the dataset beyond 500 new records.

The Dataset Browser loads 48 cached thumbnails at a time. Use **Load More** when needed. Returning to an unchanged browser view reuses the existing cards, and Accept/Uncertain/Reject updates only the selected cards instead of rebuilding the entire dataset view.

Google closed the Custom Search JSON API to new customers and plans to discontinue existing access on January 1, 2027. New Programmable Search Engines are also limited to configured sites rather than whole-web search. EVE keeps Google isolated as a replaceable adapter so its eventual removal does not affect master datasets.

## Optional semantic filtering

Double-click `install_ai_features.bat` once if PyTorch and Transformers are not already installed. Then enable **Semantic filtering** in Dataset Collector. EVE compares each downloaded image with the text query and any positive/negative references, assigns query/reference/final scores, and routes it through the thresholds in Settings. The CLIP model downloads once on first use, runs on CUDA when available, and is released after collection.

## Start EVE

1. Install Python 3.10 or newer from [python.org](https://www.python.org/downloads/). On Windows, enable **Add Python to PATH** during setup.
2. Install the standard dependencies once (Pillow for image handling and Selenium for the optional browser collector):

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Double-click `start_eve.bat` for normal use, or run `python main.py` while developing.

No terminal is required after this initial setup.

## Master dataset layout

Each project has an `images` folder for preserved master copies, `captions` for `.txt` sidecars, `references`, `metadata`, `exports`, and JSON project files. Accepted/uncertain/rejected are metadata states, which avoids duplicating or repeatedly moving master image files.

Every export creates a new directory and never overwrites or recompresses the master images. **Universal** is the default preset.

## Notes

- Imported images begin as **Uncertain** so a person explicitly reviews them.
- Removal always asks for confirmation and stages recovery copies under `metadata/trash`. Rejected images remain in the master dataset unless explicitly removed.
- Technical project data is stored in readable JSON, so the dataset is not tied to EVE or any specific trainer.
