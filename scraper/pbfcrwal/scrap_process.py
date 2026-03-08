import sys
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from pbfcrwal.spiders.pbf_nord_pas_de_calais_spider import PbfNordPasDeCalaisSpider

def run(output_file):
    settings = get_project_settings()
    settings.update({
        "FEEDS": {
            output_file: {"format": "jsonlines"},
        }
    })
    process = CrawlerProcess(settings)
    process.crawl(PbfNordPasDeCalaisSpider)
    process.start()

if __name__ == "__main__":
    output_file = sys.argv[1] if len(sys.argv) > 1 else "output.json"
    run(output_file)

