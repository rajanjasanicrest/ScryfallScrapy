"""
Convert JSONL files (set_name_language.jsonl) to Excel files.
Extracts specific columns from card data and creates Excel spreadsheets.
"""
import json
import os
from pathlib import Path
import pandas as pd
from collections import defaultdict


def extract_card_data(source_card_data, front_url='', back_url='', card_url='', set_card_count=0):
    """Extract specific fields from card data according to the required format"""
    
    # Handle legalities safely
    legalities = source_card_data.get('legalities', {}) or {}
    
    # Handle two-face cards - get front face data
    card_faces = source_card_data.get('card_faces', [])
    if card_faces and len(card_faces) > 0:
        front_face = card_faces[0]
        mana_cost_front = front_face.get('mana_cost', '')
        oracle_text_front = front_face.get('oracle_text', '')
        colors_front = front_face.get('colors', [])
    else:
        # Single face card
        mana_cost_front = source_card_data.get('mana_cost', '')
        oracle_text_front = source_card_data.get('oracle_text', '')
        colors_front = source_card_data.get('colors', [])
    
    # Handle numeric values that might be None
    cmc = source_card_data.get('cmc', '')
    if cmc is None:
        cmc = ''
    elif isinstance(cmc, (int, float)):
        cmc = str(cmc)
    
    # Helper function to convert values to strings, handling None and booleans
    def to_str(value):
        if value is None:
            return ''
        if isinstance(value, bool):
            return str(value).lower()
        return str(value)
    
    # Handle ID fields that might be None
    tcgplayer_id = source_card_data.get('tcgplayer_id') or source_card_data.get('tcgplayer_etched_id')
    tcgplayer_id = str(tcgplayer_id) if tcgplayer_id is not None else ''
    
    cardmarket_id = source_card_data.get('cardmarket_id')
    cardmarket_id = str(cardmarket_id) if cardmarket_id is not None else ''
    
    mtgo_id = source_card_data.get('mtgo_id')
    mtgo_id = str(mtgo_id) if mtgo_id is not None else ''
    
    card_data = {
        "name": source_card_data.get('name', ''),
        "printed_name": source_card_data.get('printed_name', ''),
        "tcgplayer_id": tcgplayer_id,
        "cardmarket_id": cardmarket_id,
        "oracle_id": source_card_data.get('oracle_id', ''),
        "mtgo_id": mtgo_id,
        "multiverse_ids": ','.join(list(map(str, source_card_data.get('multiverse_ids', [])))),
        "language": source_card_data.get('lang', ''),
        "released_at": source_card_data.get('released_at', ''),
        "layout": source_card_data.get('layout', ''),
        "mana_cost_front": mana_cost_front,
        "cmc": cmc,
        'colors_front': ','.join(colors_front),
        'color_identity': ','.join(source_card_data.get('color_identity', [])),
        'games': ','.join(source_card_data.get('games', [])),
        "type_line": source_card_data.get('type_line', ''),
        "printed_type_line": source_card_data.get('printed_type_line', ''),
        "oracle_text_front": oracle_text_front,
        "printed_text": source_card_data.get('printed_text', ''),
        "power": source_card_data.get('power', ''),
        "toughness": source_card_data.get('toughness', ''),
        "card_number": source_card_data.get('collector_number', ''),
        "rarity": source_card_data.get('rarity', ''),
        "artist": source_card_data.get('artist', ''),
        "reserved": to_str(source_card_data.get('reserved', '')),
        "foil": to_str(source_card_data.get('foil', '')),
        "nonfoil": to_str(source_card_data.get('nonfoil', '')),
        "finishes": ','.join(source_card_data.get('finishes', [])),
        "oversized": to_str(source_card_data.get('oversized', '')),
        "promo": to_str(source_card_data.get('promo', '')),
        "reprint": to_str(source_card_data.get('reprint', '')),
        "variation": to_str(source_card_data.get('variation', '')),
        "flavor_text": source_card_data.get('flavor_text', ''),
        # legalities:
        "standard": legalities.get('standard', ''),
        "future": legalities.get('future', ''),
        "historic": legalities.get('historic', ''),
        "timeless": legalities.get('timeless', ''),
        "gladiator": legalities.get('gladiator', ''),
        "pioneer": legalities.get('pioneer', ''),
        "explorer": legalities.get('explorer', ''),
        "modern": legalities.get('modern', ''),
        "legacy": legalities.get('legacy', ''),
        "pauper": legalities.get('pauper', ''),
        "vintage": legalities.get('vintage', ''),
        "penny": legalities.get('penny', ''),
        "commander": legalities.get('commander', ''),
        "oathbreaker": legalities.get('oathbreaker', ''),
        "standardbrawl": legalities.get('standardbrawl', ''),
        "brawl": legalities.get('brawl', ''),
        "alchemy": legalities.get('alchemy', ''),
        "paupercommander": legalities.get('paupercommander', ''),
        "duel": legalities.get('duel', ''),
        "oldschool": legalities.get('oldschool', ''),
        "premodern": legalities.get('premodern', ''),
        "predh": legalities.get('predh', ''),
        "set_name": source_card_data.get('set_name', ''),
        "cards_in_set": set_card_count,
        "set_abbreviation": source_card_data.get('set', ''),
        "set_type": source_card_data.get('set_type', ''),
        "front_image_url": front_url,
        "back_image_url": back_url,
        # for be use:
        "card_url": card_url,
    }
    
    return card_data


def convert_jsonl_to_excel(jsonl_file, output_dir='excel_output'):
    """Convert a single JSONL file to Excel"""
    cards = []
    
    # Read all cards from JSONL file
    with open(jsonl_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    card_data = json.loads(line)
                    cards.append(card_data)
                except json.JSONDecodeError as e:
                    print(f"Error parsing line in {jsonl_file}: {e}")
                    continue
    
    if not cards:
        print(f"No cards found in {jsonl_file}")
        return None
    
    # Get set_card_count (total number of cards in the set)
    set_card_count = len(cards)
    
    # Extract card data for each card
    extracted_cards = []
    for card in cards:
        # Get image URLs (added by images pipeline)
        front_url = card.get('front_url', '')
        back_url = card.get('back_url', '')
        
        # Get card URL (scryfall_uri or uri)
        card_url = card.get('scryfall_uri', '') or card.get('uri', '')
        
        # Extract required fields
        extracted_card = extract_card_data(
            card,
            front_url=front_url,
            back_url=back_url,
            card_url=card_url,
            set_card_count=set_card_count
        )
        extracted_cards.append(extracted_card)
    
    # Create DataFrame with columns in the specified order
    # Note: set_name appears twice in the original spec, keeping it once
    column_order = [
        "name", "printed_name", "tcgplayer_id", "cardmarket_id", "oracle_id", "mtgo_id",
        "multiverse_ids", "language", "released_at", "layout", "mana_cost_front", "cmc",
        "colors_front", "color_identity", "games", "type_line", "printed_type_line",
        "oracle_text_front", "printed_text", "power", "toughness", "card_number", "rarity",
        "artist", "reserved", "foil", "nonfoil", "finishes", "oversized", "promo", "reprint",
        "variation", "flavor_text",
        # legalities:
        "standard", "future", "historic", "timeless", "gladiator", "pioneer", "explorer",
        "modern", "legacy", "pauper", "vintage", "penny", "commander", "oathbreaker",
        "standardbrawl", "brawl", "alchemy", "paupercommander", "duel", "oldschool",
        "premodern", "predh",
        # set info:
        "set_name", "cards_in_set", "set_abbreviation", "set_type",
        # images:
        "front_image_url", "back_image_url",
        # other:
        "card_url"
    ]
    
    df = pd.DataFrame(extracted_cards, columns=column_order)
    
    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)
    
    # Generate output filename
    jsonl_filename = Path(jsonl_file).stem  # e.g., "tmt_en"
    excel_filename = f"{jsonl_filename}.xlsx"
    excel_path = os.path.join(output_dir, excel_filename)
    
    # Write to Excel
    df.to_excel(excel_path, index=False, engine='openpyxl')
    
    print(f"Converted {jsonl_file} -> {excel_path} ({len(extracted_cards)} cards)")
    return excel_path


def main():
    """Main function to convert all JSONL files to Excel"""
    cards_data_dir = Path('cards_data')
    output_dir = 'excel_output'
    
    if not cards_data_dir.exists():
        print(f"Directory {cards_data_dir} does not exist!")
        return
    
    # Find all JSONL files
    jsonl_files = list(cards_data_dir.glob('*.jsonl'))
    
    if not jsonl_files:
        print(f"No JSONL files found in {cards_data_dir}")
        return
    
    print(f"Found {len(jsonl_files)} JSONL files to convert...")
    print("-" * 80)
    
    converted = 0
    failed = 0
    
    for jsonl_file in jsonl_files:
        try:
            convert_jsonl_to_excel(jsonl_file, output_dir)
            converted += 1
        except Exception as e:
            print(f"Error converting {jsonl_file}: {e}")
            failed += 1
    
    print("-" * 80)
    print(f"Conversion complete: {converted} files converted, {failed} failed")
    print(f"Excel files saved to: {output_dir}/")


if __name__ == '__main__':
    main()

