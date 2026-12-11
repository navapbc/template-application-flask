import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import boto3
import botocore
import smart_open
from botocore.config import Config

##################################
# Path parsing utils
##################################


def is_s3_path(path: str | Path) -> bool:
    return str(path).startswith("s3://")


def split_s3_url(path: str) -> tuple[str, str]:
    parts = urlparse(path)
    bucket_name = parts.netloc
    prefix = parts.path.lstrip("/")
    return (bucket_name, prefix)


def get_s3_bucket(path: str) -> str | None:
    return urlparse(path).hostname


def get_s3_file_key(path: str) -> str:
    return urlparse(path).path[1:]


def get_file_name(path: str) -> str:
    return Path(path).name


def join(*parts: str) -> str:
    """
    Join string parts of a path together.

    This is useful when working with paths that could contain s3 prefixes
    which don't work as well with the Pathlib joining. If you know your paths
    are never s3 paths, use pathlib joining instead.
    """
    return os.path.join(*parts)


##################################
# File reading utils
##################################


def open_stream(
    path: str | Path, mode: str = "r", encoding: str | None = None, content_type: str | None = None
) -> Any:
    if is_s3_path(path):
        s3_client = boto3.client(
            "s3",
            config=Config(
                max_pool_connections=10,
                connect_timeout=60,
                read_timeout=60,
                retries={"max_attempts": 10},
            ),
        )
        so_transport_params: dict[str, Any] = {"client": s3_client}

        # By default all files uploaded to s3 have a generic "application/octet-stream" content-type
        # which means if they're opened in a browser they always download.
        # We can set the content type (mimetype) by passing it to the create multipart upload function.
        # See: https://github.com/piskvorky/smart_open?tab=readme-ov-file#s3-advanced-usage
        if content_type:
            so_transport_params["client_kwargs"] = {
                "S3.Client.create_multipart_upload": {"ContentType": content_type}
            }

        return smart_open.open(path, mode, transport_params=so_transport_params, encoding=encoding)
    else:
        return smart_open.open(path, mode, encoding=encoding)


def read_file(path: str | Path, mode: str = "r", encoding: str | None = None) -> str:
    """Simple function for just getting all of the contents of a file"""
    with open_stream(path, mode, encoding) as input_file:
        return input_file.read()


##################################
# S3 Utilities
##################################


def get_s3_client(boto_session: boto3.Session | None = None) -> botocore.client.BaseClient:
    """Returns an S3 client, wrapping around boiler plate if you already have a session"""
    if boto_session:
        return boto_session.client("s3")

    return boto3.client("s3")
