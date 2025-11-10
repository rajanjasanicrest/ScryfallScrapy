import scrapy
import json
import os
import re
from urllib.parse import urlparse, urljoin, urlunparse, parse_qs, urlencode
from scryfall.items import CardItem


class CardScraperSpider(scrapy.Spider):
    name = "card_scraper"
    allowed_domains = ["scryfall.com", "api.scryfall.com", 'cards.scryfall.io']
    
    def __init__(self, *args, **kwargs):
        super(CardScraperSpider, self).__init__(*args, **kwargs)
        # Load set URLs from JSON file
        sets_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'sets_urls.json')
        with open(sets_file, 'r', encoding='utf-8') as f:
            all_set_urls = json.load(f)
        
        # Allow offset and limit for processing sets (e.g., -a offset_sets=5 -a limit_sets=10)
        offset = int(kwargs.get('offset_sets', 0))
        limit = int(kwargs.get('limit_sets', 0))
        
        # Apply offset first
        if offset > 0:
            if offset >= len(all_set_urls):
                self.logger.error(f"Offset {offset} is greater than or equal to total sets ({len(all_set_urls)})")
                self.set_urls = []
            else:
                all_set_urls = all_set_urls[offset:]
                self.logger.info(f"Starting from set #{offset + 1} (offset: {offset})")
        
        # Then apply limit if specified
        if limit > 0:
            self.set_urls = all_set_urls[:limit]
            if offset > 0:
                self.logger.info(f"TEST MODE: Processing sets {offset + 1} to {offset + limit} ({limit} sets)")
            else:
                self.logger.info(f"TEST MODE: Limited to first {limit} sets")
        else:
            self.set_urls = all_set_urls
        
        # Directory where cards are saved (should match pipeline output_dir)
        self.cards_data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'cards_data')
        
        # Dictionary to cache existing card IDs per set_name_language
        self.existing_card_ids = {}
        self.existing_card_urls = {}
        
        self.logger.info(f"Loaded {len(self.set_urls)} set URLs to process")

    def start_requests(self):
        """Start by requesting each set URL"""
        for item in self.set_urls:
            set_url = item['url']
            yield scrapy.Request(
                url=set_url,
                callback=self.parse_set_page,
                meta={'set_url': set_url}
            )

    def _load_existing_card_ids(self, set_name, language):
        """Load existing card IDs from JSONL file if it exists"""
        key = f"{set_name}_{language}"
        
        # Check cache first
        if key in self.existing_card_ids:
            return self.existing_card_ids[key]
        
        # Check if JSONL file exists
        jsonl_file = os.path.join(self.cards_data_dir, f"{key}.jsonl")
        existing_ids = set()
        
        if os.path.exists(jsonl_file):
            try:
                with open(jsonl_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            try:
                                card_data = json.loads(line)
                                card_id = card_data.get('id')
                                if card_id:
                                    existing_ids.add(card_id)
                            except json.JSONDecodeError:
                                continue
                
                self.logger.info(f"Found {len(existing_ids)} existing cards in {key}.jsonl")
            except Exception as e:
                self.logger.warning(f"Error loading existing cards from {jsonl_file}: {e}")
        
        # Cache the result
        self.existing_card_ids[key] = existing_ids
        return existing_ids

    def _load_existing_card_urls(self, set_name, language):
        """Load existing card URLs from JSONL file if it exists"""
        key = f"{set_name}_{language}"
        
        # Check cache first
        if key in self.existing_card_urls:
            return self.existing_card_urls[key]
        
        # Check if JSONL file exists
        jsonl_file = os.path.join(self.cards_data_dir, f"{key}.jsonl")
        existing_urls = set()
        
        if os.path.exists(jsonl_file):
            try:
                with open(jsonl_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            try:
                                card_data = json.loads(line)
                                card_url = card_data.get('scryfall_uri').replace('?utm_source=api','')
                                if card_url:
                                    existing_urls.add(card_url)
                            except json.JSONDecodeError:
                                continue
                
                self.logger.info(f"Found {len(existing_urls)} existing card urls in {key}.jsonl")
            except Exception as e:
                self.logger.warning(f"Error loading existing card urls from {jsonl_file}: {e}")
        
        # Cache the result
        self.existing_card_urls[key] = existing_urls
        return existing_urls

    def parse_set_page(self, response):
        """Parse a set page to extract all card URLs"""
        set_url = response.meta['set_url']
        
        # Extract set_name and language from the URL
        parsed = urlparse(set_url)
        path = parsed.path  # e.g., '/sets/tmt' or '/sets/mar/es'
        path_parts = path.replace('/sets/', '').split('/')
        set_name = path_parts[0]
        language = path_parts[1] if len(path_parts) > 1 else 'en'
        
        # Load existing card IDs to skip already scraped cards
        existing_urls = self._load_existing_card_urls(set_name, language)
        
        if existing_urls:
            self.logger.info(f"Processing set: {set_name}, language: {language} (resuming - {len(existing_urls)} cards already scraped)")
        else:
            self.logger.info(f"Processing set: {set_name}, language: {language}")
        
        # Find all links containing '/card/' in the href
        card_links = response.css('a[href*="/card/"]::attr(href)').getall()
        
        # Also check for card links in data attributes or other places
        # Some cards might be in different HTML structures
        card_links.extend(response.xpath('//a[contains(@href, "/card/")]/@href').getall())
        
        # Check if cards are loaded via JavaScript/API - look for data attributes
        # Some set pages might have card data in data attributes
        card_data_attrs = response.xpath('//*[@data-card-id or @data-card-name]').getall()
        
        # If no card links found, log a warning
        if not card_links and not card_data_attrs:
            self.logger.warning(f"No card links found on {set_url}. Page might use JavaScript to load cards.")
        
        # Remove duplicates and make absolute URLs
        unique_card_urls = set()
        for link in card_links:
            if '/card/' in link:
                absolute_url = urljoin(response.url, link)
                # Remove fragment if present
                absolute_url = absolute_url.split('#')[0]
                if absolute_url not in existing_urls:
                    unique_card_urls.add(absolute_url)
                else:
                    self.logger.debug(f"Skipping already scraped card: {absolute_url} ({set_name}/{language})")
        
        self.logger.info(f"Found {len(unique_card_urls)} unique card URLs in set {set_name}/{language}")
        
        # For each card URL, first request the card page to find JSON URL
        for card_url in unique_card_urls:
            yield scrapy.Request(
                url=card_url,
                callback=self.parse_card_page_for_json_url,
                meta={
                    'set_name': set_name,
                    'language': language,
                    'original_card_url': card_url
                },
                errback=self.handle_error
            )

    def parse_card_page_for_json_url(self, response):
        """Parse card page to find JSON URL, then request it"""
        # Check if response is already JSON
        content_type = response.headers.get('Content-Type', b'').decode('utf-8', errors='ignore').lower()
        if 'application/json' in content_type or response.url.endswith('?format=json'):
            # Response is already JSON, use it directly
            self.logger.debug(f"Response is already JSON: {response.url}")
            item = self.parse_card_json(response)
            if item:
                yield item
            return
        
        # Check retry count
        retry_count = response.meta.get('retry_count', 0)
        max_retries = 2
        
        # Find any URL in the response that contains format=json
        try:
            json_url = self.get_json_url(response)
        except Exception as e:
            self.logger.warning(f"Error extracting JSON URL from {response.url}: {e}")
            json_url = None
        
        if json_url:
            yield scrapy.Request(
                url=json_url,
                callback=self.parse_card_json,
                meta={
                    'set_name': response.meta['set_name'],
                    'language': response.meta['language'],
                    'original_card_url': response.meta['original_card_url']
                },
                errback=self.handle_error
            )
        else:
            # Retry the request if we haven't exceeded max retries
            if retry_count < max_retries:
                self.logger.info(f"Retrying {response.url} (attempt {retry_count + 1}/{max_retries})")
                yield scrapy.Request(
                    url=response.url,
                    callback=self.parse_card_page_for_json_url,
                    meta={
                        'set_name': response.meta['set_name'],
                        'language': response.meta['language'],
                        'original_card_url': response.meta.get('original_card_url', response.url),
                        'retry_count': retry_count + 1
                    },
                    errback=self.handle_error,
                    dont_filter=True  # Allow retrying the same URL
                )
            else:
                self.logger.warning(f"Could not find format=json URL in response from {response.url} after {max_retries} retries")

    def get_json_url(self, response):
        """Find any URL in the response that has format=json in it"""
        # Check if response is TextResponse before using CSS selectors
        from scrapy.http import TextResponse
        if not isinstance(response, TextResponse):
            # Response is not text/HTML, fall back to URL construction
            self.logger.debug(f"Response is not TextResponse, constructing JSON URL from {response.url}")
            return self._construct_json_url(response.url)
        
        json_urls = []
        
        try:
            # Search for links with format=json in href
            json_urls.extend(response.css('a[href*="format=json"]::attr(href)').getall())
            
            # Also search using XPath for any attribute containing format=json
            json_urls.extend(response.xpath('//@href[contains(., "format=json")]').getall())
            json_urls.extend(response.xpath('//@src[contains(., "format=json")]').getall())
            json_urls.extend(response.xpath('//@data-url[contains(., "format=json")]').getall())
            
            # Also search in script tags and other text content
            json_urls.extend(response.xpath('//script/text()[contains(., "format=json")]').getall())
        except Exception as e:
            # If CSS/XPath fails, fall back to URL construction
            self.logger.debug(f"Could not parse response HTML: {e}, constructing JSON URL")
            return self._construct_json_url(response.url)
        
        # Remove duplicates and make absolute URLs
        unique_json_urls = set()
        for url in json_urls:
            if 'format=json' in url:
                # Extract URL from text if it's in a script tag
                if url.startswith('http'):
                    absolute_url = urljoin(response.url, url)
                else:
                    # Try to extract URL from text content
                    url_pattern = r'https?://[^\s"\'<>]+format=json[^\s"\'<>]*'
                    matches = re.findall(url_pattern, url)
                    if matches:
                        absolute_url = matches[0]
                    else:
                        absolute_url = urljoin(response.url, url)
                
                absolute_url = absolute_url.split('#')[0]  # Remove fragment
                unique_json_urls.add(absolute_url)
        
        if unique_json_urls:
            # Return the first found JSON URL
            json_url = list(unique_json_urls)[0]
            self.logger.debug(f"Found JSON URL: {json_url}")
            return json_url
        
        # Fallback: construct JSON URL from current response URL
        return self._construct_json_url(response.url)
    
    def _construct_json_url(self, url):
        """Construct JSON format URL from a given URL"""
        parsed = urlparse(url)
        if 'format=json' in parsed.query:
            return url
        
        # Construct JSON format URL
        if parsed.query:
            query_params = parse_qs(parsed.query)
            query_params['format'] = ['json']
        else:
            query_params = {'format': ['json']}
        
        new_query = urlencode(query_params, doseq=True)
        json_url = urlunparse((
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            ''
        ))
        
        self.logger.debug(f"Using constructed JSON URL: {json_url}")
        return json_url

    def parse_card_json(self, response):
        """Parse the JSON response from a card URL"""
        try:
            card_data = json.loads(response.text)
            set_name = response.meta['set_name']
            language = response.meta['language']
            card_id = card_data.get('id')
            
            # Check if this card was already scraped
            # existing_ids = self._load_existing_card_ids(set_name, language)
            # if card_id and card_id in existing_ids:
            #     self.logger.debug(f"Skipping already scraped card: {card_id} ({set_name}/{language})")
            #     return None
            
            item = CardItem()
            item['set_name'] = set_name
            item['language'] = language
            item['card_data'] = card_data
            
            # Add card ID to existing set to avoid duplicates in same run
            # if card_id:
            #     existing_ids.add(card_id)
            
            self.logger.debug(f"Scraped card from {item['set_name']}/{item['language']}")
            return item
            
        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse JSON from {response.url}: {e}")
            return None

    def handle_error(self, failure):
        """Handle request errors"""
        self.logger.error(f"Request failed: {failure.request.url}")
        self.logger.error(f"Error: {failure.value}")
