"""360-degree product views: a set of photos taken around the item, played as a draggable rotation."""
import re

from django.core.exceptions import ValidationError
from django.db import transaction

from .images import process_spin_frame
from .models import Product360Frame

MIN_FRAMES = 8
MAX_FRAMES = 72


def natural_key(upload):
    """Sort IMG_2.jpg before IMG_10.jpg, the way phone cameras number photos."""
    name = (getattr(upload, "name", "") or "").lower()
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", name)]


def prepare_frames(files, reverse=False):
    """Validate and shrink every frame in memory first, so a bad photo cancels the whole upload."""
    files = sorted(files, key=natural_key)
    if not files:
        return []
    if len(files) < MIN_FRAMES:
        raise ValidationError(f"A 360° view needs at least {MIN_FRAMES} photos (you chose {len(files)}). Take 16 to 36 for the smoothest turn.")
    if len(files) > MAX_FRAMES:
        raise ValidationError(f"Please use at most {MAX_FRAMES} photos for one 360° view (you chose {len(files)}).")
    frames = []
    for f in files:
        frames.append(process_spin_frame(f))
        f.seek(0)
    if reverse:
        frames.reverse()
    return frames


@transaction.atomic
def replace_frames(product, frames):
    """Swap the product's 360° frames for the new set (files of the old set are deleted)."""
    clear_frames(product, save=False)
    for position, content in enumerate(frames):
        obj = Product360Frame(product=product, position=position)
        obj.image.save(f"frame-{position:03d}.webp", content, save=False)
        obj.save()
    product.spin_count = len(frames)
    product.save(update_fields=["spin_count", "updated_at"])


def clear_frames(product, save=True):
    for frame in list(product.spin_frames.all()):
        name = frame.image.name
        frame.delete()
        if name:
            frame.image.storage.delete(name)
    product.spin_count = 0
    if save:
        product.save(update_fields=["spin_count", "updated_at"])
