"""Private interviewer MP3s in the Neon bucket declared in neon.ts."""

from uuid import UUID

import boto3  # type: ignore[import-untyped]
from botocore.config import Config  # type: ignore[import-untyped]
from botocore.exceptions import ClientError  # type: ignore[import-untyped]

from intvia.audio_store import AudioKind, AudioStore
from intvia.config.loader import Settings, require


class NeonAudioStore:
    bucket = "uploads"

    def __init__(self, settings: Settings, previous: AudioStore) -> None:
        endpoint, region, key, secret = require(
            settings,
            "AWS_ENDPOINT_URL_S3",
            "AWS_REGION",
            "AWS_ACCESS_KEY_ID",
            "AWS_SECRET_ACCESS_KEY",
        )
        self.client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name=region,
            aws_access_key_id=key,
            aws_secret_access_key=secret,
            config=Config(s3={"addressing_style": "path"}),
        )
        self.previous = previous

    def _prefix(self, session_id: str) -> str:
        return f"interviews/{UUID(session_id)}/"

    def put(self, session_id: str, ref: str, kind: AudioKind, mp3: bytes) -> None:
        self.client.put_object(
            Bucket=self.bucket,
            Key=self._prefix(session_id) + ref,
            Body=mp3,
            ContentType="audio/mpeg",
        )

    def get(self, session_id: str, ref: str) -> bytes | None:
        try:
            response = self.client.get_object(
                Bucket=self.bucket, Key=self._prefix(session_id) + ref
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] not in {"NoSuchKey", "NotFound", "404"}:
                raise
            return self.previous.get(session_id, ref)
        with response["Body"] as stream:
            return bytes(stream.read())

    def delete_session(self, session_id: str) -> None:
        pages = self.client.get_paginator("list_objects_v2")
        for page in pages.paginate(Bucket=self.bucket, Prefix=self._prefix(session_id)):
            for item in page.get("Contents", []):
                self.client.delete_object(Bucket=self.bucket, Key=item["Key"])
        self.previous.delete_session(session_id)
