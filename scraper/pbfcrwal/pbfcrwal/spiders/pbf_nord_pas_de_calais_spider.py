# Spider Scrapy pour récupérer les métadonnées du fichier PBF Nord-Pas-de-Calais
# depuis le site Geofabrik (miroir officiel des données OpenStreetMap).
#
# Navigation sur le site :
#   geofabrik.de → europe → france → nord-pas-de-calais
#
# Ce spider est déclenché par le DAG Airflow "pbf_scraper" via scrap_process.py.
# Il ne télécharge PAS le fichier PBF — il récupère juste les métadonnées (URL + date).

import scrapy
from scrapy.http import Response
from scrapy.selector import Selector
from pbfcrwal.items import PbfcrwalItem


class PbfNordPasDeCalaisSpider(scrapy.Spider):
    name = 'pbf_nord_pas_de_calais'
    allowed_domains = ['download.geofabrik.de']
    # Page directe de la région — pas besoin de crawler toute l'arborescence
    start_urls = ['https://download.geofabrik.de/europe/france/nord-pas-de-calais.html']

    def parse(self, response: Response):
        """
        Extrait l'URL du fichier .osm.pbf et les métadonnées de la page Geofabrik.

        :param response: La réponse HTTP de la page Geofabrik
        :return: Un item contenant l'URL du fichier PBF et le texte de métadonnées
        """
        item = PbfcrwalItem()

        # Le texte du premier <li> de la page contient la date de dernière modification
        # XPath absolu identifié manuellement en inspectant le DOM de Geofabrik
        specific_text = response.xpath('/html/body/div[4]/div[1]/ul[1]/li[1]/text()').get()
        item['text'] = specific_text.strip()

        # Sélectionne le premier lien se terminant par ".osm.pbf" sur la page
        # urljoin() transforme le chemin relatif en URL absolue
        pbf_link = response.css('a[href$=".osm.pbf"]::attr(href)').get()
        item['url'] = response.urljoin(pbf_link) if pbf_link else None

        yield item