import json
import re
from urllib.parse import urlparse

# Read the JSON file
with open('sets_urls.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

# Extract unique set names
unique_set_names = set()

# Language codes that appear in URLs (common ones)
language_codes = ['en', 'es', 'fr', 'de', 'it', 'pt', 'ja', 'ko', 'ru', 'zhs', 'zht']

for item in data:
    url = item['url']
    # Parse the URL to get the path
    parsed = urlparse(url)
    path = parsed.path  # e.g., '/sets/tmt' or '/sets/mar/es'
    
    # Remove '/sets/' prefix
    if path.startswith('/sets/'):
        path_part = path[6:]  # Remove '/sets/'
        
        # Check if it ends with a language code
        parts = path_part.split('/')
        set_name = parts[0]  # The set name is always the first part
        
        unique_set_names.add(set_name)

# Sort the set names for better readability
sorted_set_names = sorted(unique_set_names)

# Print results
print(f"Total unique set names: {len(unique_set_names)}")
print(f"\nFirst 20 set names:")
for i, set_name in enumerate(sorted_set_names[:20], 1):
    print(f"{i}. {set_name}")

print(f"\nLast 20 set names:")
for i, set_name in enumerate(sorted_set_names[-20:], len(sorted_set_names) - 19):
    print(f"{i}. {set_name}")

# Save to a file for reference
with open('unique_set_names.txt', 'w', encoding='utf-8') as f:
    for set_name in sorted_set_names:
        f.write(f"{set_name}\n")

print(f"\nAll unique set names saved to 'unique_set_names.txt'")

