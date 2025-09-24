import os
import boto3
from django.conf import settings
from django.core.management.base import BaseCommand
from products.models import ProductAttachment
import mimetypes


class Command(BaseCommand):
    help = 'Upload all Attachment files to S3 and update their file paths'

    def handle(self, *args, **options):
        bucket_name = settings.AWS_STORAGE_BUCKET_NAME
        region = settings.AWS_S3_REGION_NAME
        cloud_front_domain = settings.AWS_S3_CUSTOM_DOMAIN

        s3 = boto3.client(
            's3',
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=region,
        )

        attachments = ProductAttachment.active_objects.all()
        total = attachments.count()
        uploaded = 0

        for attachment in attachments:
            file_field = attachment.attachment
            relative_path = file_field.name  # relative to MEDIA_ROOT
            local_path = f"{os.path.join(settings.MEDIA_ROOT, relative_path)}"
            print(local_path, "local_path=====")

            if not os.path.exists(local_path):
                self.stdout.write(self.style.WARNING(f"File missing: {local_path}"))
                continue

            # Use the relative path as the S3 key
            s3_key = relative_path.replace("\\", "/")  # ensure consistent separators
            full_s3_key = f"media/{s3_key}"

            # Guess the content type
            content_type, _ = mimetypes.guess_type(local_path)
            extra_args = {"ContentType": content_type} if content_type else {}

            # Upload to S3 with correct Content-Type
            with open(local_path, 'rb') as f:
                s3.upload_fileobj(f, bucket_name, full_s3_key, ExtraArgs=extra_args)

            # Update file field to the same relative path
            file_field.name = s3_key
            attachment.save(update_fields=['attachment'])
            uploaded += 1

            s3_url = f"https://{cloud_front_domain}/{full_s3_key}"
            self.stdout.write(self.style.SUCCESS(f"Uploaded and updated: {s3_url}"))

        self.stdout.write(self.style.SUCCESS(f"Done. Uploaded {uploaded}/{total} attachments."))
