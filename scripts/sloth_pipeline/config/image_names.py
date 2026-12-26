"""The images the pipeline builds."""

# By the short name used on the command line, in build.json and in the
# gate1-<kind>.txt file names.
IMAGES = {"prod": "sloth-image", "dev": "sloth-image-dev"}


def find_image_kind(image):
    """"prod" or "dev" for the name of an image, or None for another image."""
    return next((k for k, name in IMAGES.items() if name == image), None)
