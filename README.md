# Card Scraper Spider

This spider scrapes Magic: The Gathering card data from Scryfall, organized by set name and language.

## How It Works

1. **Loads Set URLs**: Reads all set URLs from `sets_urls.json`
2. **Processes Each Set**: For each set URL, extracts set name and language
3. **Finds Card URLs**: Scrapes the set page to find all card URLs (containing `/card/`)
4. **Gets JSON Data**: For each card, requests the JSON format (`?format=json`)
5. **Organizes by Set**: Pipeline groups cards by `set_name_language` and saves to JSON files

## Output Structure

Cards are saved incrementally in the `cards_data/` directory with the following naming convention:
- `{set_name}_{language}.jsonl` (default) or `{set_name}_{language}.json` (if JSON array mode enabled)

For example:
- `tmt_en.jsonl` - Teenage Mutant Ninja Turtles set, English (JSONL format)
- `mar_es.jsonl` - Marvel Universe set, Spanish (JSONL format)
- `spm_fr.json` - Marvel's Spider-Man set, French (JSON array format)

### Output Formats

**Default: JSONL Format** (Recommended)
- One JSON object per line
- Efficient for incremental writes
- Memory-friendly (can process line by line)
- If spider crashes, no data loss (each line is valid JSON)
- Convert to JSON arrays later using: `python convert_jsonl_to_json.py`

**JSON Array Format** (Optional)
- Standard JSON array format `[{...}, {...}]`
- Enable in settings: `CARD_PIPELINE_USE_JSON_ARRAY = True`
- More readable but slightly less efficient for incremental writes

## Usage

### Full Scrape (All Sets)
```bash
scrapy crawl card_scraper
```

### Test Mode (Limited Sets)
Test with just a few sets first:
```bash
scrapy crawl card_scraper -a limit_sets=5
```

This will only process the first 5 sets from `sets_urls.json`.

### With Custom Output Directory
You can modify the output directory in `scryfall/pipelines.py` (change `self.output_dir` in `CardSetPipeline.__init__`).

## Settings

The spider is configured with:
- **Concurrent requests**: Configurable (default: 100)
- **Download delay**: Configurable (default: 0)
- **Pipeline**: Automatically enabled to organize cards by set_name_language
- **Incremental writing**: Cards are written to disk immediately as they're scraped (no memory bloat)

### Pipeline Settings

To use JSON array format instead of JSONL, add to `scryfall/settings.py`:
```python
CARD_PIPELINE_USE_JSON_ARRAY = True
```

Default is `False` (uses JSONL format, which is more efficient for incremental writes).

## Notes

- The spider processes all 2,680 set URLs from `sets_urls.json`
- **Cards are written incrementally** - no memory bloat, safe from crashes
- Files are written immediately as cards are scraped (using `flush()`)
- If a set page doesn't have card links (JavaScript-loaded), a warning will be logged
- The pipeline creates the `cards_data/` directory automatically
- If the spider crashes, you can resume - existing files will be appended to (JSONL) or continued (JSON arrays)

## Converting JSONL to JSON Arrays

If you used the default JSONL format and want JSON arrays:

```bash
python convert_jsonl_to_json.py
```

This converts all `.jsonl` files in `cards_data/` to `.json` files with proper JSON array format.

## Troubleshooting

If you encounter issues:
1. **No cards found**: Some set pages might use JavaScript. Check the logs for warnings.
2. **Rate limiting**: If you get blocked, increase `DOWNLOAD_DELAY` in `settings.py`
3. **File corruption**: If a JSON array file is corrupted (incomplete), you can delete it and re-scrape that set, or manually fix the closing bracket
4. **Memory issues**: Should not occur - cards are written incrementally, not stored in memory

