import scrapy
from urllib.parse import urljoin


class SetsUrlExtractorSpider(scrapy.Spider):
    name = "sets_url_extractor"
    allowed_domains = ["scryfall.com"]
    start_urls = ["https://scryfall.com/sets"]
    
    def __init__(self):
        self.unique_urls = set()

    def parse(self, response):
        # Find all links (a tags) with href attributes
        links = response.css('a[href]::attr(href)').getall()
        
        # Filter links that contain "sets/" and make them absolute URLs
        for link in links:
            if 'sets/' in link:
                # Make absolute URL
                absolute_url = urljoin(response.url, link)
                # Remove any fragment identifiers
                absolute_url = absolute_url.split('#')[0]
                
                # Add to set to ensure uniqueness
                if absolute_url not in self.unique_urls:
                    self.unique_urls.add(absolute_url)
                    yield {
                        'url': absolute_url
                    }
