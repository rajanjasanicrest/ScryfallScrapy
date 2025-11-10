# Define your item pipelines here
#
# Don't forget to add your pipeline to the ITEM_PIPELINES setting
# See: https://docs.scrapy.org/en/latest/topics/item-pipeline.html


# useful for handling different item types with a single interface
from itemadapter import ItemAdapter
import json
import os
import threading
from collections import defaultdict

from scrapy import Request
from scrapy.pipelines.images import ImagesPipeline


class ScryfallPipeline:
    def process_item(self, item, spider):
        return item


class CardSetPipeline:
    """
    Pipeline that organizes cards by set_name and language,
    saving them incrementally to set_name_language.json files.
    Uses JSONL format (one JSON object per line) for efficient incremental writes.
    Can optionally write as JSON arrays (set use_json_array=True in settings).
    """
    
    def __init__(self, use_json_array=False):
        self.output_dir = 'cards_data'
        self.use_json_array = use_json_array
        # Dictionary to track open file handles: {set_name_language: file_handle}
        self.file_handles = {}
        # Dictionary to track if file has been started (for JSON array format)
        self.file_started = {}
        # Dictionary to track card counts per set
        self.card_counts = defaultdict(int)
        # Lock for thread-safe file operations
        self.lock = threading.Lock()
        
    @classmethod
    def from_crawler(cls, crawler):
        """Create pipeline instance from crawler settings"""
        use_json_array = crawler.settings.getbool('CARD_PIPELINE_USE_JSON_ARRAY', False)
        return cls(use_json_array=use_json_array)
        
    def open_spider(self, spider):
        """Called when the spider is opened"""
        # Create output directory if it doesn't exist
        os.makedirs(self.output_dir, exist_ok=True)
        spider.logger.info(f"CardSetPipeline initialized. Output directory: {self.output_dir}")
        spider.logger.info("Writing cards incrementally as they are scraped...")
        
    def _get_file_handle(self, key, spider):
        """Get or create a file handle for a set_name_language key"""
        if key not in self.file_handles:
            if self.use_json_array:
                filename = f"{key}.json"
                filepath = os.path.join(self.output_dir, filename)
                file_exists = os.path.exists(filepath) and os.path.getsize(filepath) > 0
                
                # Check if file is complete (ends with ])
                file_complete = False
                if file_exists:
                    try:
                        with open(filepath, 'r', encoding='utf-8') as check_f:
                            # Read last few characters to check if it ends with ]
                            check_f.seek(max(0, os.path.getsize(filepath) - 10))
                            last_chars = check_f.read().strip()
                            file_complete = last_chars.endswith(']')
                    except:
                        file_complete = False
                
                f = open(filepath, 'a', encoding='utf-8')
                self.file_handles[key] = f
                
                if file_complete:
                    # File is complete, remove closing bracket and add comma
                    f.seek(f.tell() - 1)  # Go back one position
                    f.truncate()  # Remove the ]
                    f.write(',\n')
                    f.flush()
                    self.file_started[key] = True
                    spider.logger.info(f"Resuming {key}.json (file was complete)")
                elif file_exists:
                    # File exists but incomplete, add comma if needed
                    f.seek(0, 2)  # Seek to end
                    pos = f.tell()
                    if pos > 2:  # File has content
                        # Check if we need to add comma
                        f.seek(max(0, pos - 2))
                        last_chars = f.read()
                        if not last_chars.rstrip().endswith(','):
                            f.seek(0, 2)  # Back to end
                            f.write(',\n')
                            f.flush()
                    self.file_started[key] = True
                    spider.logger.info(f"Resuming {key}.json (file was incomplete)")
                else:
                    # New file, write opening bracket
                    f.write('[\n')
                    f.flush()
                    self.file_started[key] = False
                
                spider.logger.debug(f"Opened file for {key}: {filename} (JSON array mode)")
            else:
                filename = f"{key}.jsonl"  # Using JSONL format for incremental writes
                filepath = os.path.join(self.output_dir, filename)
                # Open file in append mode (creates if doesn't exist)
                f = open(filepath, 'a', encoding='utf-8')
                self.file_handles[key] = f
                self.file_started[key] = False
                spider.logger.debug(f"Opened file for {key}: {filename} (JSONL mode)")
        
        return self.file_handles[key]
    
    def process_item(self, item, spider):
        """Process each card item and write it immediately to file"""
        adapter = ItemAdapter(item)
        
        # Only process CardItem
        if 'set_name' in adapter and 'language' in adapter and 'card_data' in adapter:
            set_name = adapter['set_name']
            language = adapter['language']
            card_data = adapter['card_data']
            
            # Create key for grouping: set_name_language
            key = f"{set_name}_{language}"
            
            # Write card immediately to file (thread-safe)
            with self.lock:
                try:
                    f = self._get_file_handle(key, spider)
                    
                    if self.use_json_array:
                        # Write as JSON array (with comma handling)
                        json_str = json.dumps(card_data, ensure_ascii=False, indent=2)
                        
                        # Add comma if not the first card
                        if self.file_started[key]:
                            f.write(',\n')
                        else:
                            self.file_started[key] = True
                        
                        # Write card with indentation
                        lines = json_str.split('\n')
                        for line in lines:
                            f.write('  ' + line + '\n')
                        
                    else:
                        # Write card as a single-line JSON (JSONL format)
                        json_line = json.dumps(card_data, ensure_ascii=False)
                        f.write(json_line + '\n')
                    
                    f.flush()  # Ensure data is written to disk immediately
                    
                    self.card_counts[key] += 1
                    
                    # Log every 10 cards to avoid spam
                    if self.card_counts[key] % 10 == 0:
                        spider.logger.info(f"{key}: {self.card_counts[key]} cards written")
                    else:
                        spider.logger.debug(f"Written card to {key} (total: {self.card_counts[key]})")
                        
                except Exception as e:
                    spider.logger.error(f"Error writing card to {key}: {e}")
            
        return item
    
    def close_spider(self, spider):
        """Called when the spider is closed - close all file handles"""
        spider.logger.info("Closing file handles...")
        
        # Close all open file handles
        for key, f in self.file_handles.items():
            try:
                if self.use_json_array:
                    # Write closing bracket for JSON array
                    f.write('\n]')
                f.close()
                
                ext = '.json' if self.use_json_array else '.jsonl'
                spider.logger.info(f"Closed {key}{ext} ({self.card_counts[key]} cards total)")
            except Exception as e:
                spider.logger.error(f"Error closing file for {key}: {e}")
        
        total_cards = sum(self.card_counts.values())
        total_files = len(self.file_handles)
        format_type = "JSON arrays" if self.use_json_array else "JSONL (one JSON object per line)"
        
        spider.logger.info(f"Pipeline complete: {total_files} files created, {total_cards} total cards saved")
        spider.logger.info(f"Files are in {format_type} format")
        if not self.use_json_array:
            spider.logger.info(f"To convert to JSON arrays, run: python convert_jsonl_to_json.py")


class ScryfallImagesPipeline(ImagesPipeline):
    """
    Images pipeline that uses Scrapy's asynchronous downloader and S3 storage.
    Adds front_url/back_url fields pointing to uploaded assets.
    """

    def __init__(self, store_uri, download_func=None, settings=None, bucket_name=None, region_name=None):
        self.bucket_name = bucket_name
        self.region_name = region_name or "us-east-2"
        super().__init__(store_uri, download_func=download_func, settings=settings)

    @classmethod
    def from_crawler(cls, crawler):
        store_uri = crawler.settings.get("IMAGES_STORE")
        if not store_uri:
            raise ValueError("IMAGES_STORE setting is required for ScryfallImagesPipeline.")

        bucket_name = crawler.settings.get("AWS_BUCKET_NAME")
        region_name = crawler.settings.get("AWS_REGION_NAME", "us-east-2")

        pipeline = super().from_crawler(crawler)
        pipeline.bucket_name = bucket_name
        pipeline.region_name = region_name
        
        # Store for logging in open_spider
        pipeline._bucket_name = bucket_name
        pipeline._region_name = region_name
        pipeline._store_uri = store_uri
        
        return pipeline
    
    def open_spider(self, spider):
        """Called when spider opens"""
        super().open_spider(spider)
        spider.logger.info(f"ScryfallImagesPipeline opened - bucket={self._bucket_name}, region={self._region_name}, store={self._store_uri}")
        spider.logger.info("ScryfallImagesPipeline ready to process images")
    
    def process_item(self, item, spider):
        """Override to ensure we process items even without image_urls field"""
        spider.logger.info(f"ScryfallImagesPipeline.process_item called for item")
        # Set empty image_urls if not present (required by base class)
        adapter = ItemAdapter(item)
        if 'image_urls' not in adapter or not adapter.get('image_urls'):
            adapter['image_urls'] = []
            spider.logger.debug(f"Set empty image_urls field on item")
        
        # Log item structure for debugging
        card_data = adapter.get("card_data", {})
        card_id = card_data.get("id", "unknown")
        spider.logger.info(f"Processing item for card {card_id}")
        
        # Call parent process_item
        result = super().process_item(item, spider)
        spider.logger.debug(f"Parent process_item returned: {type(result)}")
        return result

    def get_media_requests(self, item, info):
        """Generate media requests for card images"""
        info.spider.logger.info(f"ScryfallImagesPipeline.get_media_requests called")
        adapter = ItemAdapter(item)
        card_data = adapter.get("card_data", {})
        set_name = adapter.get("set_name", "unknown")
        language = adapter.get("language", "en")
        card_id = card_data.get("id")

        if not card_id:
            info.spider.logger.warning(f"No card ID found, skipping image download")
            return []

        # Single face defaults
        media_entries = []
        card_faces = card_data.get("card_faces") or []

        if card_faces:
            info.spider.logger.debug(f"Card {card_id} has {len(card_faces)} faces")
            # Front face
            front_face = card_faces[0]
            front_url = front_face.get("image_uris", {}).get("png")
            if front_url:
                media_entries.append(("front", front_url))
                info.spider.logger.debug(f"Found front image URL: {front_url}")

            # Back face if available
            if len(card_faces) > 1:
                back_face = card_faces[1]
                back_url = back_face.get("image_uris", {}).get("png")
                if back_url:
                    media_entries.append(("back", back_url))
                    info.spider.logger.debug(f"Found back image URL: {back_url}")
        else:
            front_url = (card_data.get("image_uris") or {}).get("png")
            if front_url:
                media_entries.append(("front", front_url))
                info.spider.logger.debug(f"Found single face image URL: {front_url}")

        if not media_entries:
            info.spider.logger.warning(f"No image URLs found for card {card_id}")
            return []

        info.spider.logger.info(f"Requesting {len(media_entries)} images for card {card_id}")

        requests = []
        for face, url in media_entries:
            req = Request(
                url,
                meta={
                    "image_meta": {
                        "set_name": set_name,
                        "language": language,
                        "card_id": card_id,
                        "face": face,
                    },
                    "item_meta": {
                        "set_name": set_name,
                        "language": language,
                    },
                },
            )
            info.spider.logger.debug(f"Created request for {face} image: {url}")
            requests.append(req)
        
        return requests

    def file_path(self, request, response=None, info=None, *, item=None):
        meta = request.meta.get("image_meta", {})
        set_name = meta.get("set_name", "unknown")
        card_id = meta.get("card_id", "unknown")
        face = meta.get("face", "front")
        return f"new/{set_name}/{card_id}_{face}.png"

    def item_completed(self, results, item, info):
        """Called when all image downloads are completed"""
        adapter = ItemAdapter(item)
        front_url = None
        back_url = None

        info.spider.logger.debug(f"Processing image download results for card")

        for success, data in results:
            if not success:
                info.spider.logger.warning(f"Image download failed: {data}")
                continue
            path = data.get("path")
            if not path:
                continue

            # Determine face based on path suffix
            if path.endswith("_front.png"):
                front_url = self._build_s3_url(path)
                info.spider.logger.debug(f"Front image uploaded: {front_url}")
            elif path.endswith("_back.png"):
                back_url = self._build_s3_url(path)
                info.spider.logger.debug(f"Back image uploaded: {back_url}")

        # Update card_data with image URLs
        card_data = adapter.get("card_data", {})
        if front_url:
            card_data["front_url"] = front_url
        if back_url:
            card_data["back_url"] = back_url
        adapter["card_data"] = card_data

        return item

    def _build_s3_url(self, path):
        if self.region_name == "us-east-1":
            return f"https://{self.bucket_name}.s3.amazonaws.com/{path}"
        return f"https://{self.bucket_name}.s3.{self.region_name}.amazonaws.com/{path}"
