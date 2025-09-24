from django.core.management.base import BaseCommand
from opensearchpy import OpenSearch, RequestsHttpConnection
import boto3
from requests_aws4auth import AWS4Auth
from django.conf import settings
from products.opensearch_client import get_opensearch_client

class Command(BaseCommand):
    help = 'Create OpenSearch index for products'

    def handle(self, *args, **options):
        client = get_opensearch_client()

        index_name = "products"

        mapping = {
            "settings": {
                "number_of_shards": 1,
                "analysis": {
                    "analyzer": {
                        "autocomplete": {
                            "type": "custom",
                            "tokenizer": "standard",
                            "filter": ["lowercase", "autocomplete_filter"]
                        }
                    },
                    "filter": {
                        "autocomplete_filter": {
                            "type": "edge_ngram",
                            "min_gram": 1,
                            "max_gram": 20
                        }
                    }
                }
            },
            "mappings": {
                "properties": {
                    "name": {
                        "type": "text",
                        "analyzer": "autocomplete",
                        "search_analyzer": "standard"
                    },
                    "description": {
                        "type": "text"
                    },
                    "category": {
                        "type": "keyword"
                    },
                    "price": {
                        "type": "float"
                    },
                    "tags": {
                        "type": "text",  # for partial match
                        "fields": {
                            "keyword": {
                                "type": "keyword"  # for exact match or filters
                            }
                        }
                    },
                    "suggest": {
                        "type": "completion"
                    }
                }
            }
        }

        if client.indices.exists(index=index_name):
            self.stdout.write(self.style.WARNING(f"Index '{index_name}' already exists"))
            client.indices.delete(index=index_name)
            self.stdout.write(self.style.SUCCESS(f"Index '{index_name}' deleted successfully"))

        client.indices.create(index=index_name, body=mapping)
        self.stdout.write(self.style.SUCCESS(f"Index '{index_name}' created successfully"))
