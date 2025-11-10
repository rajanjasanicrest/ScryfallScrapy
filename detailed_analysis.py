import json
from urllib.parse import urlparse
from collections import defaultdict

# Read the JSON file
with open('sets_urls.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

# Track set names and their language variants
set_name_info = defaultdict(set)

for item in data:
    url = item['url']
    parsed = urlparse(url)
    path = parsed.path
    
    if path.startswith('/sets/'):
        path_part = path[6:]  # Remove '/sets/'
        parts = path_part.split('/')
        set_name = parts[0]
        
        # Determine language (default is 'en' if no language specified)
        if len(parts) > 1:
            language = parts[1]
        else:
            language = 'en'  # Default language
        
        set_name_info[set_name].add(language)

# Sort by set name
sorted_sets = sorted(set_name_info.items())

# Print summary
print("=" * 80)
print("ANALYSIS OF SCRYFALL SET URLS")
print("=" * 80)
print(f"\nTotal unique set names: {len(set_name_info)}")
print(f"Total URLs in file: {len(data)}")

# Count sets with only English (default) vs sets with multiple languages
sets_with_only_en = sum(1 for languages in set_name_info.values() if languages == {'en'})
sets_with_multiple_languages = len(set_name_info) - sets_with_only_en

print(f"\nSets with only English (default): {sets_with_only_en}")
print(f"Sets with multiple languages: {sets_with_multiple_languages}")

# Show some examples
print("\n" + "=" * 80)
print("EXAMPLES:")
print("=" * 80)

print("\nSets with only English (first 10):")
count = 0
for set_name, languages in sorted_sets:
    if languages == {'en'} and count < 10:
        print(f"  {set_name}: {sorted(languages)}")
        count += 1

print("\nSets with multiple languages (first 10):")
count = 0
for set_name, languages in sorted_sets:
    if len(languages) > 1 and count < 10:
        print(f"  {set_name}: {sorted(languages)} ({len(languages)} languages)")
        count += 1

# Find sets with the most language variants
sets_by_language_count = sorted(set_name_info.items(), key=lambda x: len(x[1]), reverse=True)
print("\n" + "=" * 80)
print("SETS WITH MOST LANGUAGE VARIANTS (Top 10):")
print("=" * 80)
for set_name, languages in sets_by_language_count[:10]:
    print(f"  {set_name}: {len(languages)} languages - {sorted(languages)}")

# Save detailed breakdown
with open('set_analysis_detailed.txt', 'w', encoding='utf-8') as f:
    f.write("DETAILED SET ANALYSIS\n")
    f.write("=" * 80 + "\n")
    f.write(f"Total unique set names: {len(set_name_info)}\n")
    f.write(f"Total URLs: {len(data)}\n\n")
    
    f.write("All sets with their available languages:\n")
    f.write("-" * 80 + "\n")
    for set_name, languages in sorted_sets:
        f.write(f"{set_name}: {sorted(languages)}\n")

print("\n" + "=" * 80)
print("Detailed analysis saved to 'set_analysis_detailed.txt'")
print("=" * 80)

