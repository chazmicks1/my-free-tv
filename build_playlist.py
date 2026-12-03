import re
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlsplit

SOURCE = "https://raw.githubusercontent.com/nexonic-technologies/nexonic-iptv/main/playlists/countries/us.m3u"
OUTPUT = Path("public/my-free-tv.m3u")

def attr(line, key):
    match = re.search(r'\b' + key + r'="([^"]*)"', line)
    return match.group(1) if match else ""

with urlopen(SOURCE, timeout=60) as response:
    raw = response.read().decode("utf-8-sig")

if not raw.startswith("#EXTM3U"):
    raise ValueError("Invalid source playlist")

channels = []
seen = set()
info = None

for line in raw.splitlines():
    line = line.strip()

    if line.startswith("#EXTINF:"):
        info = line
        continue

    if not line or line.startswith("#") or not info:
        continue

    meta, info = info, None

    if attr(meta, "x-tier").lower() not in ("", "official"):
        continue

    if attr(meta, "tvg-country") != "US":
        continue

    if "english" not in attr(meta, "tvg-language").lower():
        continue

    url = urlsplit(line)
    if url.scheme not in ("http", "https") or not url.hostname:
        continue
    if url.username or url.password:
        continue

    name = attr(meta, "tvg-name") or meta.rsplit(",", 1)[-1]
    key = attr(meta, "tvg-id").split("@")[0] or name.lower()

    if key in seen:
        continue
    seen.add(key)

    category = attr(meta, "group-title").lower()

    if re.search(r"\b(arizona|phoenix|tucson|mesa|chandler|scottsdale|KSAZ|KNXV|KPHO|KTVK|KPNX)\b", name, re.I):
        group = "01 Arizona and Local"
    elif "sport" in category:
        group = "02 Sports"
    elif "movie" in category:
        group = "03 Movies"
    elif "comedy" in category:
        group = "04 Comedy"
    elif re.search(r"classic|retro|vintage", name, re.I):
        group = "05 Classic TV"
    elif "news" in category or "weather" in category:
        group = "06 News"
    elif "document" in category or "science" in category:
        group = "07 Documentaries"
    else:
        group = "08 USA Television"

    if 'group-title="' in meta:
        meta = re.sub(r'group-title="[^"]*"', f'group-title="{group}"', meta)
    else:
        meta = meta.replace(",", f' group-title="{group}",', 1)

    channels.append((group, name.lower(), meta, line))

if not channels:
    raise ValueError("No eligible channels found")

channels.sort()
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
OUTPUT.write_text(
    "#EXTM3U\n" + "\n".join(m + "\n" + u for _, _, m, u in channels) + "\n",
    encoding="utf-8"
)

print(f"Playlist generated: {len(channels)} channels")
