# Validação da versão 2.9.0

Data local: 6 de dezembro de 2026.

## Ambiente local

- Windows 11 Pro x64, build 26200.
- Electron 38.8.6; backend Python 3.12.16/PyInstaller 6.22.3.
- yt-dlp 2026.12.6 + EJS 0.9.0; FFmpeg/ffprobe 9.1 essentials; Deno 2.9.8.
- Aplicativo completo copiado para uma pasta temporária fora do repositório, contendo espaços e acentos. Perfil de teste independente. PATH dos processos de teste limitado ao System32: nenhuma dependência de Python, FFmpeg, Deno ou Node do sistema para executar o produto.

## Testes realizados

| Área | Evidência |
| --- | --- |
| Codec e contêiner | Quatro combinações H.264/VP9 + AAC/Opus convertidas para MP4 H.264/yuv420p/AAC. Hash das faixas copiadas permanece igual. 320×180 a 30000/1001 fps preservados. |
| YouTube real, sem cookies | Vídeo público `jNQXAC9IVRw`: MP4 com H.264/yuv420p, AAC, 320×240 a 15 fps; MP3 e M4A concluídos. ffprobe validou os arquivos. |
| Backend empacotado | Download de fixture WebM por HTTP local; MP4/MP3/M4A; HTTP 404 seguido de download bem-sucedido; persistência após reiniciar. |
| Pastas | Espaços e acentos, validação de escrita, cancelamento preservando pasta, recusa de permissão simulada mantendo preferência anterior. |
| UI Electron | Executável externo ao checkout; clique Baixar, análise imediata, falha e recuperação, caminho final, troca de pasta via diálogo simulado, persistência e ausência de exceções do renderer. |
| Responsividade | Capturas e interação em 1000×760 e 800×600, com rolagem, sem overflow horizontal. |
| Sessão | Testes asseguram ausência de cookies sem consentimento e não persistência da escolha em jobs/histórico. Erros brutos com credenciais são substituídos por mensagens fixas. |

Scripts reexecutáveis: `npm test`, `scripts/smoke_backend.py`, `scripts/smoke_ui.cjs`.
Os arquivos de mídia, perfis e relatórios detalhados permanecem apenas no diretório temporário local; não são assets da release.

## Limites da verificação

Premiere Pro 2026 está instalado, com projeto aberto e não salvo. O usuário escolheu realizar a importação manualmente. A compatibilidade foi confirmada pelos codecs/contêiner; a importação no editor não foi observada.

Nenhuma VM de Windows 10/11 cliente limpa estava disponível. Windows 10, ARM64 e políticas corporativas não foram testados. A execução no runner Windows Server 2022 do GitHub valida o empacotamento e o backend, sem equivaler a instalação limpa do cliente.

Não foram lidos cookies pessoais nem testados downloads autenticados com restrição de idade. A criptografia do navegador, sessões expiradas e restrições do YouTube podem impedir o fluxo. O instalador não é assinado digitalmente.
