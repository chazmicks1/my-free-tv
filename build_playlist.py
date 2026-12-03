import re
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlsplit

BASE = "https://raw.githubusercontent.com/nexonic-technologies/nexonic-iptv/main/playlists/"
OUTPUT = Path("public/my-free-tv.m3u")

def attr(line, key):
    match = re.search(r'\b' + re.escape(key) + r'="([^"]*)"', line)
    return match.group(1) if match else ""

def read_playlist(url):
    with urlopen(url, timeout=60) as response:
        raw = response.read().decode("utf-8-sig")

    if not raw.startswith("#EXTM3U"):
        raise ValueError("Invalid playlist")

    info = None
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("#EXTINF:"):
            info = line
        elif line and not line.startswith("#") and info:
            yield info, line
            info = None

def channel_id(meta):
    return attr(meta, "tvg-id").split("@")[0].lower()

categories = {}

review_url = "https://iptv-org.github.io/iptv/languages/eng.m3u"

if Path("sources-review.txt").exists():
    sources = Path("sources-review.txt").read_text().splitlines()
    if review_url in [s.strip() for s in sources]:
        try:
            for meta, url in read_playlist(review_url):
                key = channel_id(meta)
                if key:
                    categories[key] = attr(meta, "group-title")
            print("Review metadata loaded:", len(categories))
        except Exception as error:
            print("Optional review source unavailable:", error)

channels = []
seen = set()
seen_urls = set()

for source in ["countries/us.m3u", "all.m3u"]:
    for meta, url in read_playlist(BASE + source):

        if attr(meta, "x-tier").lower() not in ("", "official"):
            continue

        if "english" not in attr(meta, "tvg-language").lower():
            continue

        parsed = urlsplit(url)

        if parsed.scheme not in ("http", "https"):
            continue
        if not parsed.hostname or parsed.username or parsed.password:
            continue

        name = attr(meta, "tvg-name") or meta.rsplit(",", 1)[-1]
        country = attr(meta, "tvg-country")
        key = channel_id(meta) or (name.lower() + country)

        if key in seen or url in seen_urls:
            continue

        seen.add(key)
        seen_urls.add(url)

        category = (categories.get(channel_id(meta), "") + " " + attr(meta, "group-title") + " " + name).lower()

        if re.search(r"\b(arizona|phoenix|tucson|ksaz|knxv|kpho|ktvk|kpnx)\b", category):
            group = "01 Arizona and Local"
        elif "sport" in category:
            group = "02 Sports"
        elif "movie" in category:
            group = "03 Movies"
        elif "comedy" in category:
            group = "04 Comedy"
        elif re.search(r"classic|retro|vintage", category):
            group = "05 Classic TV"
        elif "news" in category or "weather" in category:
            group = "06 News"
        elif "document" in category or "science" in category:
            group = "07 Documentaries"
        elif country == "US":
            group = "08 USA Television"
        else:
            group = "09 International English"

        if 'group-title="' in meta:
            meta = re.sub(r'group-title="[^"]*"', f'group-title="{group}"', meta)
        else:
            meta = meta.replace(",", f' group-title="{group}",', 1)

        channels.append((group, name.lower(), meta, url))

if not channels:
    raise ValueError("No eligible channels found")

channels.sort()
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
OUTPUT.write_text(
    "#EXTM3U\n" + "\n".join(m + "\n" + u for _, _, m, u in channels) + "\n",
    encoding="utf-8"
)

print(f"Playlist generated: {len(channels)} channels")

# VERSION 3.0 - Additional channels and EPG

ATLAS = "https://broadcastatlas.com/official.m3u"
EPG = "https://broadcastatlas.com/guide.xml"

added = 0

try:
    extra = list(read_playlist(ATLAS))

    for meta, url in extra:
        parsed = urlsplit(url)

        if parsed.scheme not in ("http", "https"):
            continue
        if not parsed.hostname or parsed.username or parsed.password:
            continue

        if attr(meta, "radio").lower() == "true":
            continue
        if attr(meta, "is-audio").lower() == "true":
            continue

        name = attr(meta, "tvg-name") or meta.rsplit(",", 1)[-1]
        country = attr(meta, "tvg-country")
        key = channel_id(meta) or (name.lower() + country)

        if key in seen or url in seen_urls:
            continue

        category = (
            attr(meta, "group-title") + " " +
            categories.get(channel_id(meta), "")
        ).lower()

        language = attr(meta, "tvg-language").lower()
        english = (
            "english" in language or
            language in ("en", "eng") or
            channel_id(meta) in categories
        )

        if not english:
            group = "10 Worldwide and Other Languages"
        elif "sport" in category:
            group = "02 Sports"
        elif "movie" in category:
            group = "03 Movies"
        elif "comedy" in category:
            group = "04 Comedy"
        elif "classic" in category:
            group = "05 Classic TV"
        elif "news" in category or "weather" in category:
            group = "06 News"
        elif "document" in category or "science" in category:
            group = "07 Documentaries"
        elif country == "US":
            group = "08 USA Television"
        else:
            group = "09 International English"

        if 'group-title="' in meta:
            meta = re.sub(
                r'group-title="[^"]*"',
                f'group-title="{group}"',
                meta
            )
        else:
            meta = meta.replace(
                ",", f' group-title="{group}",', 1
            )

        channels.append((group, name.lower(), meta, url))
        seen.add(key)
        seen_urls.add(url)
        added += 1

except Exception as error:
    print("Additional source unavailable:", error)

channels.sort()

OUTPUT.write_text(
    f'#EXTM3U x-tvg-url="{EPG}"\n' +
    "\n".join(
        m + "\n" + u for _, _, m, u in channels
    ) + "\n",
    encoding="utf-8"
)

print(f"Additional channels added: {added}")
print(f"FINAL CHANNEL COUNT: {len(channels)}")
print(f"EPG configured: {EPG}")
