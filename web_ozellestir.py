"""flet build web çıktısını FinansKoç için özelleştirir.

Kullanım:  python web_ozellestir.py build/web icon.png

- Flet logosunu (açılış, favicon, PWA simgeleri) FinansKoç simgesiyle değiştirir.
- Beyaz/boş bekleme ekranı yerine, Python hazır olana kadar duran
  koyu, simgeli bir yükleme ekranı koyar.
- Python çalışma zamanı dosyalarını sayfa açılır açılmaz indirmeye başlatır
  (Flutter yüklenirken paralel iner, sonra önbellekten okunur).
- Web demosunda kullanılmayan 'cryptography' (şifreli PDF) paketini ve
  gereksiz bağımlılık çözümlemesini paketten çıkarır.
"""
import io
import json
import os
import re
import sys
import zipfile

from PIL import Image, ImageDraw

BG = "#121214"          # simgenin zeminiyle aynı koyu ton
ACCENT = "#D4AF37"      # simgedeki altın rengi

web = sys.argv[1]
icon_src = sys.argv[2]
icon = Image.open(icon_src).convert("RGBA")


def rounded(img, size, radius_ratio=0.22):
    im = img.resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1),
                                           radius=int(size * radius_ratio), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    return out


def save(img, rel):
    path = os.path.join(web, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)


# 1) Simgeler: favicon, PWA, apple-touch, açılış görseli
save(icon.resize((32, 32), Image.LANCZOS), "favicon.png")
save(icon.resize((192, 192), Image.LANCZOS), "icons/Icon-192.png")
save(icon.resize((512, 512), Image.LANCZOS), "icons/Icon-512.png")
save(icon.resize((192, 192), Image.LANCZOS), "icons/Icon-maskable-192.png")
save(icon.resize((512, 512), Image.LANCZOS), "icons/Icon-maskable-512.png")
save(icon.resize((192, 192), Image.LANCZOS).convert("RGB"), "icons/apple-touch-icon-192.png")
save(rounded(icon, 256), "fk-logo.png")
for n, s in ((1, 128), (2, 256), (3, 384), (4, 512)):
    for mode in ("light", "dark"):
        save(rounded(icon, s), f"splash/img/{mode}-{n}x.png")

# 2) manifest.json
mpath = os.path.join(web, "manifest.json")
if os.path.exists(mpath):
    m = json.load(open(mpath, encoding="utf-8"))
    m.update({"name": "FinansKoç", "short_name": "FinansKoç",
              "description": "Çevrimdışı gelir-gider ve bütçe koçu",
              "background_color": BG, "theme_color": BG})
    json.dump(m, open(mpath, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# 3) index.html
ipath = os.path.join(web, "index.html")
html = open(ipath, encoding="utf-8").read()

pyodide_url = re.search(r'pyodideUrl:\s*"([^"]+)"', html)
preloads = ""
if pyodide_url:
    base = pyodide_url.group(1).rsplit("/", 1)[0] + "/"
    for f in ("pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"):
        preloads += f'  <link rel="preload" href="{base}{f}" as="fetch" crossorigin="anonymous">\n'
    preloads += f'  <link rel="modulepreload" href="{base}pyodide.asm.mjs" crossorigin="anonymous">\n'
    preloads += f'  <link rel="modulepreload" href="{base}pyodide.mjs" crossorigin="anonymous">\n'
preloads += '  <link rel="preload" href="assets/app/app.zip" as="fetch" crossorigin="anonymous">\n'

head_extra = f"""  <meta name="theme-color" content="{BG}">
{preloads}  <style id="fk-loader-style">
    html, body {{ background:{BG} !important; }}
    #fk-loader {{ position:fixed; inset:0; z-index:9999; background:{BG};
      display:flex; flex-direction:column; align-items:center; justify-content:center;
      font-family: -apple-system, "Segoe UI", Roboto, Arial, sans-serif; color:#F5F5F5;
      transition: opacity .35s ease; }}
    #fk-loader img {{ width:132px; height:132px; border-radius:30px;
      box-shadow: 0 10px 40px rgba(212,175,55,.18); }}
    #fk-loader .ad {{ margin-top:22px; font-size:24px; font-weight:700; letter-spacing:.3px; }}
    #fk-loader .durum {{ margin-top:8px; font-size:14px; color:#A1A1AA; min-height:18px; }}
    #fk-loader .bar {{ margin-top:22px; width:180px; height:4px; border-radius:4px;
      background:rgba(255,255,255,.08); overflow:hidden; }}
    #fk-loader .bar i {{ display:block; height:100%; width:8%; border-radius:4px;
      background:{ACCENT}; transition: width .6s ease; }}
    #fk-loader .not {{ position:absolute; bottom:28px; font-size:12px; color:#71717A;
      text-align:center; padding:0 24px; }}
  </style>
"""
html = html.replace("</head>", head_extra + "</head>", 1)
html = re.sub(r"<title>.*?</title>", "<title>FinansKoç · Web Demo</title>", html, flags=re.S)
if "<title>" not in html:
    html = html.replace("</head>", "  <title>FinansKoç · Web Demo</title>\n</head>", 1)
html = re.sub(r'(<meta name="apple-mobile-web-app-title" content=")[^"]*', r"\1FinansKoç", html)
html = re.sub(r'(<meta name="description" content=")[^"]*',
              r"\1FinansKoç: çevrimdışı gelir-gider ve bütçe koçu (web demo)", html)

# Flet'in açılış görselini kaldır, yerine kendi yükleme ekranımız
html = re.sub(r'<picture id="splash">.*?</picture>', "", html, flags=re.S)

loader = f"""
  <div id="fk-loader" role="status" aria-live="polite">
    <img src="fk-logo.png" alt="FinansKoç">
    <div class="ad">FinansKoç</div>
    <div class="durum" id="fk-durum">Arayüz yükleniyor…</div>
    <div class="bar"><i id="fk-bar"></i></div>
    <div class="not">İlk açılış biraz sürebilir, sonraki açılışlar önbellekten hızlı gelir.<br>Demo verileri yalnızca bu tarayıcıda tutulur.</div>
  </div>
  <script>
    (function () {{
      var bar = document.getElementById("fk-bar"), durum = document.getElementById("fk-durum");
      var hedef = 8, gizlendi = false;
      function ilerle(p, yazi) {{ hedef = Math.max(hedef, p); bar.style.width = hedef + "%"; if (yazi) durum.textContent = yazi; }}
      // yavaş ağda bile çubuk dursun gibi görünmesin
      var t = setInterval(function () {{ if (hedef < 90) ilerle(hedef + 1); }}, 700);
      window.fkGizle = function () {{
        if (gizlendi) return; gizlendi = true; clearInterval(t); ilerle(100, "Hazır");
        var el = document.getElementById("fk-loader");
        setTimeout(function () {{ el.style.opacity = "0"; setTimeout(function () {{ el.remove(); }}, 400); }}, 150);
      }};
      flet.flutterAppLoaded.then(function () {{ ilerle(45, "Python motoru başlatılıyor…"); }});
      var asil = globalThis.jsConnect;
      globalThis.jsConnect = function (appId, args, dartOnMessage) {{
        ilerle(55, "Uygulama paketi açılıyor…");
        var ilk = true;
        return asil(appId, args, function (data) {{
          if (ilk) {{ ilk = false; ilerle(95, "Ekran hazırlanıyor…"); setTimeout(window.fkGizle, 600); }}
          return dartOnMessage(data);
        }});
      }};
      setTimeout(window.fkGizle, 90000); // emniyet
    }})();
  </script>
"""
# jsConnect python.js içinde tanımlanıyor; sarmalayıcı ondan sonra çalışmalı
html = html.replace('<script src="flutter_bootstrap.js" async></script>',
                    loader + '  <script src="flutter_bootstrap.js" async></script>', 1)
open(ipath, "w", encoding="utf-8").write(html)

# 4) Uygulama paketi: web'de kullanılmayan ağır paketleri çıkar
zpath = os.path.join(web, "assets", "app", "app.zip")
if os.path.exists(zpath):
    drop = ("__pypackages__/cryptography", "__pypackages__/cffi", "__pypackages__/pycparser",
            "__pypackages__/_cffi_backend")
    src = zipfile.ZipFile(zpath)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for item in src.infolist():
            n = item.filename
            if n.startswith(drop):
                continue
            if n == "icon.png":          # web'de pencere simgesi yok
                continue
            data = src.read(n)
            if n == "requirements.txt":
                continue                  # paketler zaten __pypackages__ içinde
            if n == "pyproject.toml":
                data = re.sub(rb"dependencies\s*=\s*\[[^\]]*\]", b"dependencies = []", data)
            out.writestr(item, data)
    src.close()
    open(zpath, "wb").write(buf.getvalue())

print("FinansKoç web özelleştirmesi tamam:", web)
