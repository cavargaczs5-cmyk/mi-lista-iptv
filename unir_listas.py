import urllib.request
import re
from collections import Counter

URLS = [
    "https://raw.githubusercontent.com/JMigue85/IPTV-SV/refs/heads/main/IPTVSV.m3u",
    "https://iptv-org.github.io/iptv/languages/spa.m3u",
    "https://www.tdtchannels.com/lists/tv.m3u8",
    "https://www.m3u.cl/lista/total.m3u"
]

PAISES_MAP = {
    "ecuador": "Ecuador", ".ec": "Ecuador",
    "el salvador": "El Salvador", ".sv": "El Salvador",
    "guatemala": "Guatemala", ".gt": "Guatemala",
    "honduras": "Honduras", ".hn": "Honduras",
    "costa rica": "Costa Rica", ".cr": "Costa Rica",
    "mexico": "México", "méxico": "México", ".mx": "México",
    "colombia": "Colombia", ".co": "Colombia",
    "peru": "Perú", "perú": "Perú", ".pe": "Perú",
    "chile": "Chile", ".cl": "Chile",
    "argentina": "Argentina", ".ar": "Argentina",
    "paraguay": "Paraguay", ".py": "Paraguay",
    "republica dominicana": "República Dominicana", "república dominicana": "República Dominicana", ".do": "República Dominicana", ".dr": "República Dominicana",
    "venezuela": "Venezuela", ".ve": "Venezuela",
    "bolivia": "Bolivia", ".bo": "Bolivia",
    "espana": "España", "españa": "España", ".es": "España", "andalucia": "España", "cataluna": "España", "madrid": "España", "galicia": "España", "valenciana": "España", "pais vasco": "España", "canarias": "España",
    "nicaragua": "Nicaragua", ".ni": "Nicaragua",
    "panama": "Panamá", "panamá": "Panamá", ".pa": "Panamá",
    "uruguay": "Uruguay", ".uy": "Uruguay",
    "puerto rico": "Puerto Rico", ".pr": "Puerto Rico",
    "cuba": "Cuba", ".cu": "Cuba",
    "estados unidos": "Estados Unidos", "usa": "Estados Unidos", ".us": "Estados Unidos"
}

def descargar(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode('utf-8', errors='ignore')
    except Exception as e:
        print(f"Error descargando {url}: {e}")
        return ""

def limpiar_nombre(nombre):
    n = nombre.lower()
    n = re.sub(r'\[.*?\]|\(.*?\)', '', n)
    for basura in ['hd', 'sd', 'fhd', 'uhd', '4k', '1080p', '720p', '576p', '480p', 'en vivo', 'live', 'tv']:
        n = re.sub(r'\b' + basura + r'\b', '', n)
    n = re.sub(r'[^a-z0-9áéíóúñ]', '', n)
    return n.strip()

def puntuar_senal(nombre, url, extra_lines):
    score = 0
    url_l = url.lower()
    nom_l = nombre.lower()
    
    # Penalizar señales que no son 24/7, geo-bloqueadas o inestables
    if any(x in nom_l for x in ['no 24/7', 'not 24/7', 'geo-blocked', 'inestable']):
        score -= 50
    
    # Priorizar servidores CDN reales frente a IPs caseras con puertos (que se congelan más)
    if url_l.startswith('https://'):
        score += 30
    if re.match(r'^https?://\d+\.\d+\.\d+\.\d+', url_l):
        score -= 25
    if any(cdn in url_l for cdn in ['akamaized', 'cloudfront', 'mdstrm', 'amagi', 'rtve.es', 'rudo.video', 'dps.live', 'wurl.tv', 'flumotion']):
        score += 25
    if url_l.endswith('.m3u8') or 'm3u8' in url_l:
        score += 10
    if any(w in url_l for w in ['youtube.com', 'twitch.tv', 'dailymotion.com', 'kick.com']):
        score -= 40

    # Priorizar mejor resolución
    if any(r in nom_l for r in ['1080', 'fhd', 'hd']):
        score += 15
    elif '720' in nom_l:
        score += 10
    elif any(r in nom_l for r in ['sd', '480', '360', '240']):
        score -= 5

    if extra_lines:
        score += 5
    return score

def detectar_grupo(group_raw, tvg_id, nombre):
    texto_busqueda = f"{group_raw} {tvg_id} {nombre}".lower()
    for clave, pais in PAISES_MAP.items():
        if clave.startswith('.'):
            if clave in tvg_id.lower():
                return pais
        else:
            if clave in group_raw.lower():
                return pais
    for clave, pais in PAISES_MAP.items():
        if not clave.startswith('.') and re.search(r'\b' + re.escape(clave) + r'\b', texto_busqueda):
            return pais

    if not group_raw or group_raw.lower() in ['undefined', 'general', 'generalistas', 'otros', 'int. otros', 'eventuales']:
        return "General"
    
    # Limpiar grupos compuestos como "News;Public" -> "News"
    grupo_limpio = group_raw.split(';')[0].strip()
    return grupo_limpio if grupo_limpio else "General"

def procesar():
    canales = {}
    
    for url in URLS:
        contenido = descargar(url)
        lineas = contenido.splitlines()
        i = 0
        while i < len(lineas):
            linea = lineas[i].strip()
            if linea.startswith('#EXTINF:'):
                extinf = linea
                extra = []
                i += 1
                while i < len(lineas) and lineas[i].strip().startswith('#'):
                    if not lineas[i].strip().startswith('#EXTINF:'):
                        extra.append(lineas[i].strip())
                    i += 1
                if i < len(lineas):
                    stream_url = lineas[i].strip()
                    if stream_url and not stream_url.startswith('#'):
                        nombre = extinf.split(',')[-1].strip()
                        m_grp = re.search(r'group-title="([^"]*)"', extinf)
                        group_raw = m_grp.group(1).strip() if m_grp else ""
                        m_id = re.search(r'tvg-id="([^"]*)"', extinf)
                        tvg_id = m_id.group(1).strip() if m_id else ""
                        
                        clave = limpiar_nombre(nombre)
                        if not clave:
                            clave = nombre.lower()
                            
                        grupo_final = detectar_grupo(group_raw, tvg_id, nombre)
                        score = puntuar_senal(nombre, stream_url, extra)
                        
                        # Si ya existe, nos quedamos con la mejor señal
                        if clave not in canales or score > canales[clave]['score']:
                            # Conservar el grupo si el anterior era Ecuador o un país
                            if clave in canales and canales[clave]['grupo'] == "Ecuador":
                                grupo_final = "Ecuador"
                            canales[clave] = {
                                'extinf': extinf,
                                'extra': extra,
                                'url': stream_url,
                                'nombre': nombre,
                                'grupo': grupo_final,
                                'score': score
                            }
            i += 1

    # Contar grupos y limitar a máximo 100 (priorizando Ecuador y países)
    paises_unicos = set(PAISES_MAP.values())
    conteo_grupos = Counter(c['grupo'] for c in canales.values())
    
    grupos_permitidos = {"Ecuador", "General"}
    for p in paises_unicos:
        if p in conteo_grupos:
            grupos_permitidos.add(p)
            
    for grp, _ in conteo_grupos.most_common():
        if len(grupos_permitidos) >= 100:
            break
        grupos_permitidos.add(grp)

    for c in canales.values():
        if c['grupo'] not in grupos_permitidos:
            c['grupo'] = "General"

    # Ordenar: 1° Ecuador, 2° Países, 3° Resto de grupos, 4° General
    def orden_grupo(c):
        g = c['grupo']
        if g == "Ecuador":
            return (0, g, c['nombre'].lower())
        elif g in paises_unicos:
            return (1, g, c['nombre'].lower())
        elif g != "General":
            return (2, g, c['nombre'].lower())
        else:
            return (3, g, c['nombre'].lower())

    lista_ordenada = sorted(canales.values(), key=orden_grupo)

    with open("lista_unificada.m3u", "w", encoding="utf-8") as f:
        f.write('#EXTM3U x-tvg-url="https://tdtchannels.com"\n\n')
        for c in lista_ordenada:
            ext = c['extinf']
            if 'group-title="' in ext:
                ext = re.sub(r'group-title="[^"]*"', f'group-title="{c["grupo"]}"', ext)
            else:
                ext = ext.replace('#EXTINF:-1', f'#EXTINF:-1 group-title="{c["grupo"]}"', 1)
            f.write(ext + "\n")
            for ex in c['extra']:
                f.write(ex + "\n")
            f.write(c['url'] + "\n\n")

if __name__ == "__main__":
    procesar()
