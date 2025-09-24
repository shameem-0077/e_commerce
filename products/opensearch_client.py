from django.conf import settings
import boto3
from requests_aws4auth import AWS4Auth
from opensearchpy import OpenSearch, RequestsHttpConnection


def get_opensearch_client():
    session = boto3.Session(
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION
    )
    credentials = session.get_credentials().get_frozen_credentials()
    
    awsauth = AWS4Auth(
        credentials.access_key,
        credentials.secret_key,
        settings.AWS_S3_REGION_NAME,
        "es",
        session_token=credentials.token
    )
    client = OpenSearch(
        hosts=[{'host': 'search-adarc-opensearch-lvq4w37rypwxop3wmerskd4ydm.aos.me-central-1.on.aws', 'port': 443}],
        http_auth=awsauth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection
    )
    return client