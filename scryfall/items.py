# Define here the models for your scraped items
#
# See documentation in:
# https://docs.scrapy.org/en/latest/topics/items.html

import scrapy


class ScryfallItem(scrapy.Item):
    # define the fields for your item here like:
    # name = scrapy.Field()
    pass


class CardItem(scrapy.Item):
    """Item for storing card data from Scryfall"""
    set_name = scrapy.Field()  # e.g., 'tmt', 'mar'
    language = scrapy.Field()  # e.g., 'en', 'es', 'fr'
    card_data = scrapy.Field()  # The full JSON card data
    image_urls = scrapy.Field()  # Required by ImagesPipeline (populated by pipeline)
    images = scrapy.Field()  # Populated by ImagesPipeline with download results