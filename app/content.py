"""Content: one sanitizer for all GitHub HTML, with every image fetched, checked, and inlined."""

import base64
import io
import re
import time
import warnings
from html import escape, unescape
from urllib.parse import urljoin, urlsplit, urlunsplit

import nh3
from PIL import Image, UnidentifiedImageError

from app.client import GitHubClient, GitHubError, TooLarge
from app.settings import (
    IMAGE_BUDGET_S,
    MAX_IMAGE_BYTES,
    MAX_IMAGE_TOTAL_BYTES,
    MAX_IMAGES,
    MAX_PIXELS_PER_DOCUMENT,
    MAX_PIXELS_PER_IMAGE,
)

# NFR-SEC-06, word for word.
_ALLOWED = (
    "a abbr b blockquote br code dd del details div dl dt em h1 h2 h3 h4 h5 h6 hr i img "
    "input ins kbd li mark ol p pre q s samp small span strong sub summary sup table tbody "
    "td tfoot th thead tr tt u ul var"
)
_TAGS = frozenset(_ALLOWED.split())
_ALIGN = {"align"}
_ATTRIBUTES = {
    "*": {"dir"},
    "a": {"href", "title"},
    "img": {"src", "alt", "title", "width", "height", "align"},
    "p": _ALIGN,
    "div": _ALIGN,
    **{f"h{level}": _ALIGN for level in range(1, 7)},
    "td": {"align", "colspan", "rowspan"},
    "th": {"align", "colspan", "rowspan"},
    "ol": {"start"},
    "input": {"type", "checked", "disabled"},
    "details": {"open"},
}
_ALERTS = ("note", "tip", "important", "warning", "caution")
_CLASSES = {
    "div": {"markdown-alert", *(f"markdown-alert-{alert}" for alert in _ALERTS)},
    "p": {"markdown-alert-title"},
}
_FORCED = {
    "input": {"type": "checkbox", "disabled": "disabled"},
    "details": {"open": "open"},
}
_LINK_SCHEMES = {"http", "https", "mailto"}

# NFR-SEC-09: Pillow opens only these; the MIME type follows the format Pillow detects.
_FORMATS = ["PNG", "JPEG", "GIF", "WEBP"]
_MIME = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
    "MPO": "image/jpeg",  # a JPEG with extra frames, opened by the JPEG decoder
    "GIF": "image/gif",
    "WEBP": "image/webp",
}
_SVG = re.compile(r"<svg[\s/>]")

# FR-MD-08: GitHub draws these with JavaScript, so they show as labelled source.
_SOURCE_KINDS = {
    "mermaid": "Diagram (Mermaid source)",
    "geojson": "Map (GeoJSON source)",
    "topojson": "Map (TopoJSON source)",
    "stl": "3D model (STL source)",
    "math": "Math (source)",
}
_SOURCE_PRE = re.compile(
    r'<pre\b[^>]*\blang="(' + "|".join(_SOURCE_KINDS) + r')"', re.IGNORECASE
)
_DISPLAY_MATH = re.compile(
    r"<math-renderer\b[^>]*\bjs-display-math\b[^>]*>(.*?)</math-renderer>",
    re.IGNORECASE | re.DOTALL,
)
# nh3's serializer always double-quotes every attribute, so this reads its img tags exactly.
_IMG = re.compile(r'<img((?:\s+[^\s=>]+="[^"]*")*)\s*/?>')
_ATTRIBUTE = re.compile(r'([^\s=>]+)="([^"]*)"')


class Images:
    """The run's image downloader: every fetch through the one client, within one budget."""

    def __init__(self, client: GitHubClient) -> None:
        self._client = client
        self._found: dict[str, tuple[str, int, int] | None] = {}
        self._fetched = 0
        self._downloaded = 0  # bytes fetched, toward the run's 50 MB, per NFR-SEC-05
        self._bytes = 0  # bytes inlined, once per use
        self._pixels = 0
        self._started: float | None = None

    def data_uri(self, url: str) -> str | None:
        """Return the image at url as a data URI, or None when it is not shown, per FR-MD-03."""
        if url not in self._found:
            self._found[url] = self._fetch(url)
        found = self._found[url]
        if found is None:
            return None
        uri, size, pixels = found
        # Counted per use: a repeated image is inlined, and decoded, once per use.
        if (
            self._bytes + size > MAX_IMAGE_TOTAL_BYTES
            or self._pixels + pixels > MAX_PIXELS_PER_DOCUMENT
        ):
            return None
        self._bytes += size
        self._pixels += pixels
        return uri

    def _fetch(self, url: str) -> tuple[str, int, int] | None:
        """Download one image within NFR-SEC-04 and NFR-SEC-05, or return None."""
        now = time.monotonic()
        if self._started is None:
            self._started = now
        room = MAX_IMAGE_TOTAL_BYTES - self._downloaded
        # Checked before each fetch, so the step ends within one request deadline of 60 s.
        if (
            self._fetched >= MAX_IMAGES
            or room <= 0
            or now - self._started >= IMAGE_BUDGET_S
        ):
            return None
        self._fetched += 1
        cap = min(MAX_IMAGE_BYTES, room)
        try:
            data = self._client.get_content(url, cap)
        except TooLarge:
            # The body reached its cap before it was refused, so the cap was downloaded.
            self._downloaded += cap
            return None
        except GitHubError:
            return None
        self._downloaded += len(data)
        return _inline(data)


def clean_html(
    html: str, raw_base: str, blob_base: str, images: Images, depth: int = 0
) -> str:
    """Sanitize GitHub's HTML with nh3, resolving every link and inlining every image.

    raw_base and blob_base are the file's folder; depth is how many folders that is below
    the repository root, so a path starting with / counts from the root, per FR-MD-02.
    """
    raw_folder, raw_root = _folder_and_root(raw_base, depth)
    blob_folder, blob_root = _folder_and_root(blob_base, depth)

    def rewrite(tag: str, attribute: str, value: str) -> str | None:
        # nh3 would report an exception through sys.unraisablehook, a traceback on stderr.
        try:
            if tag == "a" and attribute == "href":
                return _href(value, blob_folder, blob_root)
            if tag == "img" and attribute == "src":
                return images.data_uri(_resolve(value, raw_folder, raw_root))
            return value
        except Exception:  # noqa: BLE001 - per NFR-SEC-06 the filter never raises
            return None

    cleaned = nh3.clean(
        _label_sources(html),
        tags=_TAGS,
        clean_content_tags={"script", "style"},
        attributes=_ATTRIBUTES,
        attribute_filter=rewrite,
        strip_comments=True,
        link_rel=None,
        set_tag_attribute_values=_FORCED,
        url_schemes=_LINK_SCHEMES,
        allowed_classes=_CLASSES,
    )
    return _IMG.sub(_alt_text, cleaned)


def _folder_and_root(base: str, depth: int) -> tuple[str, str]:
    folder = base if base.endswith("/") else base + "/"
    return folder, urljoin(folder, "../" * depth)


def _resolve(value: str, folder: str, root: str) -> str:
    """Resolve a relative URL against the file's folder, or the root for a path starting with /."""
    value = value.strip()
    if value.startswith("/") and not value.startswith("//"):
        return urljoin(root, value.lstrip("/"))
    return urljoin(folder, value)


def _href(value: str, folder: str, root: str) -> str | None:
    """Keep a link only as http, https, mailto, or a # fragment, per NFR-SEC-06."""
    if value.startswith("#"):
        return value
    # Rebuilt from its parts, so the URL written is the one whose scheme was checked.
    parts = urlsplit(_resolve(value, folder, root))
    return urlunsplit(parts) if parts.scheme in _LINK_SCHEMES else None


def _inline(data: bytes) -> tuple[str, int, int] | None:
    """Return the data URI, size, and pixel count of an allowed image, per NFR-SEC-09."""
    try:
        with warnings.catch_warnings():
            # Pillow warns on a large image; as an error it ends here, not on stderr.
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            # Opening reads only the header; nothing is decoded.
            with Image.open(io.BytesIO(data), formats=_FORMATS) as image:
                mime, pixels = _MIME[image.format or ""], image.width * image.height
    except UnidentifiedImageError:
        # Not one of the four rasters, so it may be an SVG; never parsed in Python.
        if not _SVG.search(data[:1024].decode("utf-8", errors="ignore")):
            return None
        mime, pixels = "image/svg+xml", 0
    except Exception:  # noqa: BLE001 - a bomb or any other refusal is not shown, per NFR-SEC-09
        return None
    if pixels > MAX_PIXELS_PER_IMAGE:
        return None
    return (
        f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}",
        len(data),
        pixels,
    )


def _label_sources(html: str) -> str:
    """Put FR-MD-08's label before each block GitHub draws with JavaScript."""
    html = _SOURCE_PRE.sub(
        lambda m: f"<p><strong>{_SOURCE_KINDS[m[1].lower()]}</strong></p>{m[0]}", html
    )
    return _DISPLAY_MATH.sub(
        lambda m: f"<p><strong>{_SOURCE_KINDS['math']}</strong></p><pre>{m[1]}</pre>",
        html,
    )


def _alt_text(match: re.Match[str]) -> str:
    """Replace an image left without a source by its alt text, per FR-MD-03."""
    attributes = dict(_ATTRIBUTE.findall(match[1]))
    if "src" in attributes:
        return match[0]
    # GitHub wraps every image in a link to it, so the text stays inside that link.
    alt = unescape(attributes.get("alt", "")).strip() or "image"
    return f"<em>{escape(alt)}</em>"
