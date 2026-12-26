from typing import BinaryIO

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings

BUCKET = "documents"

# Everything that boto3 raises when the storage is down or refuses a request.
FileStorageError = (BotoCoreError, ClientError)

client = boto3.client(
    "s3",
    endpoint_url=settings.rustfs_url,
    aws_access_key_id="athena",
    aws_secret_access_key=settings.rustfs_secret_key.get_secret_value(),
    region_name="us-east-1",
    config=Config(s3={"addressing_style": "path"}, connect_timeout=5, retries={"max_attempts": 2}),
)


def save(key: str, file: BinaryIO) -> None:
    file.seek(0)
    try:
        client.put_object(Bucket=BUCKET, Key=key, Body=file)
    except client.exceptions.NoSuchBucket:  # only before the first file
        client.create_bucket(Bucket=BUCKET)
        file.seek(0)
        client.put_object(Bucket=BUCKET, Key=key, Body=file)


def load(key: str, target: BinaryIO) -> bool:
    """Copy a stored file into an open file. Return False if it does not exist."""
    try:
        client.download_fileobj(BUCKET, key, target)
    except ClientError as error:
        if error.response["Error"]["Code"] in ("404", "NoSuchKey", "NoSuchBucket"):
            return False
        raise
    target.flush()
    return True


def delete(key: str) -> None:
    """Delete a file. A file that does not exist is not an error."""
    client.delete_object(Bucket=BUCKET, Key=key)
