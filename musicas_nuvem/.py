import os
import json
import re
from pathlib import Path
import yt_dlp
import imageio_ffmpeg

# --- CORES PARA O TERMINAL ---
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
MAGENTA = "\033[95m"
BLUE = "\033[94m"
RESET = "\033[0m"

# --- CONFIGURAÇÕES ---
BASE_DIR = Path(__file__).resolve().parent
NUVEM_DIR = BASE_DIR / "musicas_nuvem"
HISTORICO_TXT = NUVEM_DIR / "historico_downloads.txt"
PLAYLIST_JSON = NUVEM_DIR / "playlist.json"

META_POR_GENERO = 5
DURACAO_MAXIMA_SEGUNDOS = 360  # 6 minutos
TAMANHO_MAXIMO_MB = 8.0  # Limite rígido < 8 MB

GENEROS_BUSCA = {
    "sertanejo": ["sertanejo em alta 2026 clipe oficial", "sertanejo universitario lancamento"],
    "funk": ["funk em alta 2026 clipe oficial", "funk os melhores mandelao"],
    "trap_hiphop": ["trap brasil 2026 lancamento", "hip hop nacional em alta"],
    "pop": ["pop brasil 2026 clipe oficial", "pop internacional hits"],
    "rock": ["rock nacional em alta", "rock classico hits"],
    "rap_anime": ["rap de anime em alta 2026", "geek rap oficial"]
}

TERMOS_BLOQUEADOS = [
    "set", "mix", "completo", "full album", "ao vivo completo",
    "1h", "2h", "3h", "1 hora", "2 horas", "podcast", "discografia",
    "compilacao", "so as melhores", "só as melhores", "24/7", "radio", "live"
]

def obter_caminho_ffmpeg():
    """Recupera o caminho do binário do FFmpeg via imageio-ffmpeg."""
    try:
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None

def sanitizar_nome(nome):
    """Remove caracteres inválidos para nomes de arquivos no Windows."""
    nome_limpo = re.sub(r'[\\/*?:"<>|]', '', nome)
    return " ".join(nome_limpo.split()).strip()

def eh_titulo_bloqueado(titulo):
    """Verifica se o título contém palavras de sets/compilações/lives."""
    titulo_lower = titulo.lower()
    return any(termo in titulo_lower for termo in TERMOS_BLOQUEADOS)

def carregar_historico():
    """Carrega o histórico de downloads para evitar arquivos duplicados."""
    ids = set()
    titulos = set()
    mapa_historico = {}

    if HISTORICO_TXT.exists():
        with open(HISTORICO_TXT, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split("|")
                if len(parts) == 3:
                    vid_id, title, genero = parts
                    ids.add(vid_id)
                    titulos.add(title.lower())
                    mapa_historico[title.lower()] = (vid_id, genero)

    for genero_folder in NUVEM_DIR.glob("*"):
        if genero_folder.is_dir():
            for arquivo in genero_folder.glob("*.mp3"):
                nome_sem_ext = arquivo.stem.lower()
                titulos.add(nome_sem_ext)

    return ids, titulos, mapa_historico

def registrar_historico(vid_id, titulo, genero):
    """Salva a faixa baixada no arquivo TXT de histórico."""
    HISTORICO_TXT.parent.mkdir(parents=True, exist_ok=True)
    with open(HISTORICO_TXT, "a", encoding="utf-8") as f:
        f.write(f"{vid_id}|{titulo}|{genero}\n")

def atualizar_playlist_json():
    """Gera o arquivo playlist.json com a lista de todas as músicas encontradas."""
    playlist = []

    for genero_dir in NUVEM_DIR.glob("*"):
        if genero_dir.is_dir():
            genero_nome = genero_dir.name
            for mp3_file in genero_dir.glob("*.mp3"):
                playlist.append({
                    "titulo": mp3_file.stem,
                    "genero": genero_nome,
                    "caminho_relativo": f"musicas_nuvem/{genero_nome}/{mp3_file.name}",
                    "tamanho_mb": round(mp3_file.stat().st_size / (1024 * 1024), 2)
                })

    with open(PLAYLIST_JSON, "w", encoding="utf-8") as f:
        json.dump(playlist, f, ensure_ascii=False, indent=4)

    return len(playlist)

def buscar_e_baixar():
    ffmpeg_loc = obter_caminho_ffmpeg()
    
    print(f"{CYAN}{'='*65}{RESET}")
    print(f"{CYAN}   🎵 DOWNLOADER INTELIGENTE DE MÚSICAS MP3 (< 8 MB) 🎵   {RESET}")
    print(f"{CYAN}{'='*65}{RESET}")

    if ffmpeg_loc:
        print(f"{BLUE}[INFO] FFmpeg configurado automaticamente: {ffmpeg_loc}{RESET}")
    else:
        print(f"{YELLOW}[AVISO] FFmpeg não localizado. Tentando via sistema...{RESET}")

    ids_salvos, titulos_salvos, mapa_historico = carregar_historico()
    print(f"{BLUE}[INFO] Músicas no histórico/pasta: {len(ids_salvos) | len(titulos_salvos)}{RESET}")

    total_novos_downloads = 0
    meta_total = len(GENEROS_BUSCA) * META_POR_GENERO

    for genero, termos_busca in GENEROS_BUSCA.items():
        genero_dir = NUVEM_DIR / genero
        genero_dir.mkdir(parents=True, exist_ok=True)

        baixados_neste_genero = 0
        print(f"\n{MAGENTA}► Buscando faixas para o gênero: [{genero.upper()}]{RESET}")

        for termo in termos_busca:
            if baixados_neste_genero >= META_POR_GENERO:
                break

            query = f"ytsearch30:{termo}"
            print(f"  {CYAN}↳ Pesquisando no YouTube: '{termo}'...{RESET}")

            ydl_search_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': False,
                'skip_download': True,
                'ignoreerrors': True,
                'match_filter': yt_dlp.utils.match_filter_func('!is_live')
            }
            if ffmpeg_loc:
                ydl_search_opts['ffmpeg_location'] = ffmpeg_loc

            try:
                with yt_dlp.YoutubeDL(ydl_search_opts) as ydl:
                    info = ydl.extract_info(query, download=False)
                    entries = info.get('entries', []) if info else []
            except Exception as e:
                print(f"  {RED}[AVISO] Erro na busca por '{termo}': {e}{RESET}")
                continue

            for entry in entries:
                if not entry or baixados_neste_genero >= META_POR_GENERO:
                    break

                # Pula transmissões ao vivo
                if entry.get('is_live'):
                    continue

                vid_id = entry.get('id')
                title = entry.get('title', 'Sem Titulo')
                duration = entry.get('duration', 0) or 0
                title_sanitizado = sanitizar_nome(title)
                title_key = title_sanitizado.lower()

                # 1. VALIDAÇÃO DE DUPLICATAS
                if vid_id in ids_salvos or title_key in titulos_salvos:
                    print(f"  {YELLOW}[PULANDO] '{title_sanitizado}' já existe.{RESET}")
                    continue

                # 2. VALIDAÇÃO DE DURAÇÃO (Máximo 6 minutos e maior que 0)
                if duration == 0 or duration > DURACAO_MAXIMA_SEGUNDOS:
                    dur_min = round(duration / 60, 1)
                    print(f"  {YELLOW}[IGNORADO] '{title_sanitizado}' duração inválida ou muito longa ({dur_min} min).{RESET}")
                    continue

                # 3. VALIDAÇÃO DE TÍTULO BLOQUEADO (Sets, compilações, rádios)
                if eh_titulo_bloqueado(title_sanitizado):
                    print(f"  {YELLOW}[IGNORADO] '{title_sanitizado}' parece ser set/compilação/live.{RESET}")
                    continue

                output_mp3 = genero_dir / f"{title_sanitizado}.mp3"
                output_template = str(genero_dir / f"{title_sanitizado}.%(ext)s")

                ydl_download_opts = {
                    'format': 'bestaudio/best',
                    'outtmpl': output_template,
                    'quiet': True,
                    'no_warnings': True,
                    'match_filter': yt_dlp.utils.match_filter_func('!is_live'),
                    'postprocessors': [{
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': '128',
                    }],
                }

                if ffmpeg_loc:
                    ydl_download_opts['ffmpeg_location'] = ffmpeg_loc

                total_novos_downloads += 1
                baixados_neste_genero += 1

                print(f"  {GREEN}[{total_novos_downloads}/{meta_total}] Baixando [{genero}] '{title_sanitizado}'...{RESET}")

                try:
                    video_url = f"https://www.youtube.com/watch?v={vid_id}"
                    with yt_dlp.YoutubeDL(ydl_download_opts) as ydl_dl:
                        ydl_dl.download([video_url])

                    # 4. VALIDAÇÃO RÍGIDA DE TAMANHO DE ARQUIVO (< 8 MB)
                    if output_mp3.exists():
                        tamanho_mb = output_mp3.stat().st_size / (1024 * 1024)
                        if tamanho_mb > TAMANHO_MAXIMO_MB:
                            print(f"  {RED}✖ Deletado: Arquivo ficou com {tamanho_mb:.2f} MB (> {TAMANHO_MAXIMO_MB} MB).{RESET}")
                            output_mp3.unlink()
                            total_novos_downloads -= 1
                            baixados_neste_genero -= 1
                            continue
                        else:
                            print(f"  {GREEN}✔ Concluído! Tamanho: {tamanho_mb:.2f} MB{RESET}")

                    ids_salvos.add(vid_id)
                    titulos_salvos.add(title_key)
                    registrar_historico(vid_id, title_sanitizado, genero)

                except Exception as e:
                    print(f"  {RED}✖ Falha ao baixar '{title_sanitizado}': {e}{RESET}")
                    total_novos_downloads -= 1
                    baixados_neste_genero -= 1

    print(f"\n{CYAN}[SISTEMA] Atualizando playlist.json unificada...{RESET}")
    total_playlist = atualizar_playlist_json()

    print(f"\n{GREEN}{'='*65}{RESET}")
    print(f"{GREEN}   ✔ EXECUÇÃO CONCLUÍDA! {RESET}")
    print(f"{GREEN}   • Novos downloads nesta execução: {total_novos_downloads}{RESET}")
    print(f"{GREEN}   • Total acumulado em playlist.json: {total_playlist} músicas{RESET}")
    print(f"{GREEN}{'='*65}{RESET}\n")

if __name__ == "__main__":
    buscar_e_baixar()