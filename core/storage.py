"""Keep uploaded photos in the database, so they survive restarts on hosts with temporary disks."""
import os

from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.http import Http404, HttpResponse
from django.utils.encoding import filepath_to_uri

TYPES = {".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


def _files():
    from core.models import MediaFile
    return MediaFile.objects


class DatabaseStorage(Storage):
    def _open(self, name, mode="rb"):
        row = _files().filter(name=name).first()
        if row is None:
            raise FileNotFoundError(name)
        return ContentFile(bytes(row.data), name=name)

    def _save(self, name, content):
        if hasattr(content, "seek"):
            content.seek(0)
        _files().create(name=name, data=content.read())
        return name

    def exists(self, name):
        return _files().filter(name=name).exists()

    def delete(self, name):
        _files().filter(name=name).delete()

    def size(self, name):
        return len(self._open(name).read())

    def url(self, name):
        return "/media/" + filepath_to_uri(name)


def serve_media(request, path):
    content_type = TYPES.get(os.path.splitext(path.lower())[1])
    row = _files().filter(name=path).first() if content_type else None
    if row is None:
        raise Http404("No such photo")
    response = HttpResponse(bytes(row.data), content_type=content_type)
    response["Cache-Control"] = "public, max-age=86400"
    return response
