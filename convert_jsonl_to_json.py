"""
Convert JSONL files (one JSON object per line) to JSON array files.
This script converts all .jsonl files in cards_data/ to .json files.
"""
import json
import os
from pathlib import Path

def convert_jsonl_to_json(jsonl_file, json_file):
    """Convert a JSONL file to a JSON array file"""
    cards = []
    
    try:
        with open(jsonl_file, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if line:  # Skip empty lines
                    try:
                        card = json.loads(line)
                        cards.append(card)
                    except json.JSONDecodeError as e:
                        print(f"Error parsing line {line_num} in {jsonl_file}: {e}")
                        continue
        
        # Write as JSON array
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(cards, f, ensure_ascii=False, indent=2)
        
        return len(cards)
    except Exception as e:
        print(f"Error converting {jsonl_file}: {e}")
        return 0

def main():
    cards_dir = Path('cards_data')
    
    if not cards_dir.exists():
        print(f"Directory {cards_dir} does not exist!")
        return
    
    jsonl_files = list(cards_dir.glob('*.jsonl'))
    
    if not jsonl_files:
        print("No .jsonl files found in cards_data/")
        return
    
    print(f"Found {len(jsonl_files)} JSONL files to convert...")
    
    total_cards = 0
    converted = 0
    
    for jsonl_file in jsonl_files:
        json_file = jsonl_file.with_suffix('.json')
        card_count = convert_jsonl_to_json(jsonl_file, json_file)
        
        if card_count > 0:
            converted += 1
            total_cards += card_count
            print(f"Converted {jsonl_file.name} -> {json_file.name} ({card_count} cards)")
    
    print(f"\nConversion complete: {converted} files converted, {total_cards} total cards")

if __name__ == '__main__':
    main()

