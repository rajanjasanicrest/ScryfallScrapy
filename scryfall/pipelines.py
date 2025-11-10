# Define your item pipelines here
#
# Don't forget to add your pipeline to the ITEM_PIPELINES setting
# See: https://docs.scrapy.org/en/latest/topics/item-pipeline.html


# useful for handling different item types with a single interface
from itemadapter import ItemAdapter
import json
import os
import threading
import requests
import tempfile
from collections import defaultdict
from dotenv import load_dotenv
import boto3
from botocore.exceptions import ClientError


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


class CardImagesPipeline:
    """
    Pipeline that downloads card images and uploads them to S3.
    Adds front_url and back_url to card data.
    """
    
    def __init__(self):
        # Load environment variables
        load_dotenv()
        
        self.bucket_name = os.getenv('AWS_BUCKET_NAME')
        self.aws_access_key_id = os.getenv('AWS_ACCESS_KEY_ID')
        self.aws_secret_access_key = os.getenv('AWS_SECRET_ACCESS_KEY')
        self.aws_region_name = os.getenv('AWS_REGION_NAME', 'us-east-2')
        
        # Validate required credentials
        if not all([self.bucket_name, self.aws_access_key_id, self.aws_secret_access_key]):
            raise ValueError("Missing AWS credentials in .env file. Required: AWS_BUCKET_NAME, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY")
        
        # Initialize S3 client
        self.s3_client = boto3.client(
            's3',
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
            region_name=self.aws_region_name
        )
        
        # Statistics
        self.images_uploaded = 0
        self.images_failed = 0
        
    @classmethod
    def from_crawler(cls, crawler):
        """Create pipeline instance from crawler"""
        return cls()
    
    def open_spider(self, spider):
        """Called when the spider is opened"""
        spider.logger.info(f"CardImagesPipeline initialized. S3 Bucket: {self.bucket_name}")
        spider.logger.info("Downloading and uploading card images to S3...")
    
    def _download_image(self, url, spider):
        """Download image from URL and return temporary file path"""
        try:
            response = requests.get(url, timeout=30, stream=True)
            response.raise_for_status()
            
            # Create temporary file
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.png')
            temp_file.write(response.content)
            temp_file.close()
            
            return temp_file.name
        except Exception as e:
            spider.logger.error(f"Failed to download image from {url}: {e}")
            return None
    
    def _upload_to_s3(self, file_path, s3_key, spider):
        """Upload file to S3"""
        try:
            self.s3_client.upload_file(
                file_path,
                self.bucket_name,
                s3_key,
                ExtraArgs={'ContentType': 'image/png'}
            )
            
            # Generate S3 URL (handle different S3 URL formats)
            # Standard format: https://bucket-name.s3.region.amazonaws.com/key
            # Virtual-hosted format: https://bucket-name.s3.amazonaws.com/key (if region is us-east-1)
            s3_url = f"https://{self.bucket_name}.s3.{self.aws_region_name}.amazonaws.com/{s3_key}"
            
            return s3_url
        except ClientError as e:
            spider.logger.error(f"Failed to upload {s3_key} to S3: {e}")
            return None
        except Exception as e:
            spider.logger.error(f"Unexpected error uploading {s3_key}: {e}")
            return None
    
    def _process_single_face_card(self, card_data, spider):
        """Process single face card - download front image"""
        card_id = card_data.get('id')
        set_name = card_data.get('set', 'unknown')
        image_uris = card_data.get('image_uris', {})
        png_url = image_uris.get('png')
        
        if not png_url:
            spider.logger.warning(f"No PNG URL found for card {card_id}")
            return card_data
        
        # Download image
        temp_file = self._download_image(png_url, spider)
        if not temp_file:
            self.images_failed += 1
            return card_data
        
        try:
            # Upload to S3
            s3_key = f"new/{set_name}/{card_id}_front.png"
            front_url = self._upload_to_s3(temp_file, s3_key, spider)
            
            if front_url:
                card_data['front_url'] = front_url
                self.images_uploaded += 1
                spider.logger.debug(f"Uploaded front image for card {card_id}")
            else:
                self.images_failed += 1
        finally:
            # Clean up temporary file
            try:
                os.unlink(temp_file)
            except:
                pass
        
        return card_data
    
    def _process_two_face_card(self, card_data, spider):
        """Process two face card - download front and back images"""
        card_id = card_data.get('id')
        set_name = card_data.get('set', 'unknown')
        card_faces = card_data.get('card_faces', [])
        
        if len(card_faces) < 2:
            spider.logger.warning(f"Card {card_id} has card_faces but less than 2 faces")
            return self._process_single_face_card(card_data, spider)
        
        # Process front face (first in array)
        front_face = card_faces[0]
        front_image_uris = front_face.get('image_uris', {})
        front_png_url = front_image_uris.get('png')
        
        # Process back face (second in array)
        back_face = card_faces[1]
        back_image_uris = back_face.get('image_uris', {})
        back_png_url = back_image_uris.get('png')
        
        # Download and upload front image
        if front_png_url:
            temp_file = self._download_image(front_png_url, spider)
            if temp_file:
                try:
                    s3_key = f"new/{set_name}/{card_id}_front.png"
                    front_url = self._upload_to_s3(temp_file, s3_key, spider)
                    if front_url:
                        card_data['front_url'] = front_url
                        self.images_uploaded += 1
                        spider.logger.debug(f"Uploaded front image for card {card_id}")
                    else:
                        self.images_failed += 1
                finally:
                    try:
                        os.unlink(temp_file)
                    except:
                        pass
            else:
                self.images_failed += 1
        else:
            spider.logger.warning(f"No front PNG URL found for card {card_id}")
        
        # Download and upload back image
        if back_png_url:
            temp_file = self._download_image(back_png_url, spider)
            if temp_file:
                try:
                    s3_key = f"new/{set_name}/{card_id}_back.png"
                    back_url = self._upload_to_s3(temp_file, s3_key, spider)
                    if back_url:
                        card_data['back_url'] = back_url
                        self.images_uploaded += 1
                        spider.logger.debug(f"Uploaded back image for card {card_id}")
                    else:
                        self.images_failed += 1
                finally:
                    try:
                        os.unlink(temp_file)
                    except:
                        pass
            else:
                self.images_failed += 1
        else:
            spider.logger.warning(f"No back PNG URL found for card {card_id}")
        
        return card_data
    
    def process_item(self, item, spider):
        """Process card item - download images and upload to S3"""
        adapter = ItemAdapter(item)
        
        # Only process CardItem
        if 'set_name' in adapter and 'language' in adapter and 'card_data' in adapter:
            card_data = adapter['card_data']
            
            # Check if card has card_faces (two-face card)
            if 'card_faces' in card_data and card_data['card_faces']:
                card_data = self._process_two_face_card(card_data, spider)
            else:
                # Single face card
                card_data = self._process_single_face_card(card_data, spider)
            
            # Update the card_data in the item
            adapter['card_data'] = card_data
        
        return item
    
    def close_spider(self, spider):
        """Called when the spider is closed"""
        spider.logger.info(f"CardImagesPipeline complete:")
        spider.logger.info(f"  Images uploaded: {self.images_uploaded}")
        spider.logger.info(f"  Images failed: {self.images_failed}")
