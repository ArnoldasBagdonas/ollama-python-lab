"""Safe input reads, exact originals, raw-orientation coordinates and diagnostic features."""

import hashlib
import io
import os
import stat
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

import numpy as np
from PIL import Image, ExifTags
from scipy.ndimage import gaussian_filter, sobel, maximum_filter

Image.MAX_IMAGE_PIXELS = 20_000_000
IMAGE_LIMIT = 25 * 1024**2
FORMATS = {"PNG", "JPEG", "WEBP", "TIFF", "BMP"}


def relative(root, path):
    supplied = PurePosixPath(path)
    if supplied.is_absolute():
        try:
            supplied = supplied.relative_to(root)
        except ValueError as exc:
            raise ValueError("Input must be inside the machine workspace") from exc
    if not supplied.parts or ".." in supplied.parts:
        raise ValueError("Invalid input workspace path")
    return supplied.parts


@contextmanager
def directory_fd(root, parts=()):
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in parts:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def read_upload(root, path):
    parts = relative(root, path)
    with directory_fd(root, parts[:-1]) as folder:
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
        with os.fdopen(fd, "rb") as file:
            metadata = os.fstat(file.fileno())
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > IMAGE_LIMIT:
                raise ValueError("Image must be a regular file of at most 25 MiB")
            content = file.read(IMAGE_LIMIT+1)
    if len(content) > IMAGE_LIMIT:
        raise ValueError("Image exceeds byte limit")
    return content


def normalize(content, directory, image_id, original_name):
    try:
        decoded = Image.open(io.BytesIO(content))
    except Image.DecompressionBombError as exc:
        raise ValueError("Image exceeds the decoded pixel limit") from exc
    with decoded as original:
        if original.format not in FORMATS or original.width*original.height > Image.MAX_IMAGE_PIXELS:
            raise ValueError("Unsupported image format or exceeds 20 megapixels")
        if getattr(original, "n_frames", 1) != 1:
            raise ValueError("Only single-frame images are supported")
        exif = {ExifTags.TAGS.get(key, str(key)): str(value)[:1000]
                for key, value in list(original.getexif().items())[:64] if isinstance(value, (str, int, float))}
        image = original.convert("RGB")
        image.save(directory / f"{image_id}.png")
        suffix = {"JPEG": "jpg", "TIFF": "tif"}.get(original.format, original.format.lower())
        name = f"{image_id}.{suffix}"
        (directory / "originals" / name).write_bytes(content)
        return {"id": image_id, "width": image.width, "height": image.height,
                "original": f"images/originals/{name}", "normalized": f"images/{image_id}.png",
                "original_filename": Path(original_name).name, "format": original.format,
                "sha256": hashlib.sha256(content).hexdigest(), "exif": exif,
                "coordinates": "original file pixel orientation, top-left origin, x right, y down",
                "normalization": "RGB conversion; no rotation or resize", "pixel_transform": [[1,0,0],[0,1,0],[0,0,1]]}


def box_bounds(box, size):
    x, y, right, bottom = box
    if not (0 <= x < right <= size[0] and 0 <= y < bottom <= size[1]):
        raise ValueError("ROI is outside the original pixel bounds")
    return box


def diagnostics(image, count=60):
    # Work at bounded resolution. Report candidates in crop pixel coordinates.
    preview = image.convert("L")
    preview.thumbnail((1280, 1280))
    array = np.asarray(preview, dtype=float)/255
    dx = sobel(array, axis=1)/8
    dy = sobel(array, axis=0)/8
    magnitude = np.hypot(dx, dy)
    xx = gaussian_filter(dx*dx, 1)
    yy = gaussian_filter(dy*dy, 1)
    xy = gaussian_filter(dx*dy, 1)
    harris = xx*yy-xy**2-0.04*(xx+yy)**2
    selected = (maximum_filter(harris, size=9) == harris) & (harris > 1e-8)
    y, x = np.where(selected)
    top = np.argsort(harris[y, x], kind="stable")[-count:][::-1]
    corners = [[float((xx+.5)*image.width/preview.width-.5), float((yy+.5)*image.height/preview.height-.5)]
               for xx, yy in zip(x[top], y[top])]
    edges = Image.fromarray(np.uint8(np.clip(magnitude/max(float(magnitude.max()), 1e-6), 0, 1)*255))
    return corners, edges
