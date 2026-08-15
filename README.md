# Downloader e Organizador Inteligente de Músicas MP3

Script em Python para baixar e organizar músicas em alta do YouTube em MP3 (192kbps), garantindo a ausência de duplicatas entre execuções futuras.

## Recusos e Destaques

- **Gêneros Suportados**: Sertanejo, Pop, Funk, Rock, Trap/Hip-Hop, Rap Geek / Anime.
- **Mecanismo Anti-Duplicata**: Registra IDs e títulos em `historico_downloads.txt` e escaneia a pasta local para ignorar músicas repetidas.
- **Formato de Áudio**: Conversão automática para MP3 em 192kbps (com detecção do FFmpeg).
- **Gerador de Playlist Unificada**: Atualiza automaticamente o arquivo `playlist.json` com todas as faixas acumuladas.

## Como Executar

1. Instale as dependências:
```bash
pip install -r requirements.txt
```

2. Execute o script:
```bash
python download_musicas.py
```