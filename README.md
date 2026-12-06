<div align="center">
  <img src="assets/luma.png" width="96" alt="Luma Downloader">
  <h1>Luma Downloader</h1>
  <p>Uma biblioteca desktop para organizar downloads de vídeos, áudios e playlists.</p>
  <p><strong>Windows · Electron · yt-dlp</strong></p>
</div>

---

## Sobre

O Luma Downloader é um aplicativo desktop para Windows. A interface é feita com Electron, HTML e CSS; o mecanismo de extração usa `yt-dlp` em um processo Python separado.

Use o aplicativo somente para salvar conteúdo que você tem autorização para baixar. O Luma não remove DRM nem contorna autenticação, restrições de acesso ou controles impostos pelos sites.

## Recursos

- Interface adaptável com temas claro e escuro, animações e ícones Lucide.
- Fila automática ou manual, com pausa, retomada, cancelamento e remoção.
- Downloads de vídeo, áudio e playlists, incluindo seleção de faixas individuais.
- Miniaturas, qualidade, formato, progresso, velocidade, estimativa e tamanho.
- Histórico local de itens concluídos e com falha.
- Pastas distintas para vídeos e áudios, notificações e ação para revelar o arquivo no Explorador.
- Vídeos em MP4/H.264/AAC, com cópia das faixas compatíveis e conversão seletiva; yuv420p quando há recodificação.
- FFmpeg, ffprobe, Deno e Python incluídos no instalador, sem configuração de PATH.
- Sessão opcional do navegador, somente com consentimento explícito por envio de link.

## Instalação

Baixe `Luma-Downloader-Setup-2.9.0.exe` na [release 2.9.0](https://github.com/IcaroMatheusz/LumaDownloader/releases/tag/v2.9.0), execute-o e siga as etapas exibidas. A instalação padrão é por usuário; não é necessário instalar Python, Node.js, FFmpeg ou alterar o PATH. Para atualizar, feche o Luma e execute o novo instalador. As preferências e o histórico ficam no perfil local do usuário, fora da pasta de instalação.

O suporte previsto é **Windows 10 (22H2) e Windows 11, x64**. Windows 7/8, x86 e ARM64 nativo não são suportados. Windows 10 e emulação ARM64 não foram testados nesta release. O instalador não possui assinatura digital; políticas do Smart App Control ou de uma organização podem bloquear sua execução. Não desative proteções do sistema: confirme a procedência, compare o SHA256 publicado e consulte o administrador quando necessário.

Se houver uma versão portátil ZIP, extraia **todo o arquivo** para uma pasta e execute `Luma Downloader.exe` dentro dela. Não mova o executável para fora dessa pasta.

## Desenvolvimento no Windows

### Pré-requisitos

- Windows 10/11 de 64 bits.
- Node.js LTS e npm.
- Python 3.12 x64 disponível pelo comando `py` ou `python`.
- PowerShell.

### Preparar e iniciar

No PowerShell, a partir da pasta do projeto:

```powershell
npm ci
npm run prepare:tools
npm run build:backend
npm start
```

Na primeira compilação, o script cria um ambiente Python local e instala as dependências listadas em `requirements.txt`. É necessário acesso à internet para instalar dependências.

### Gerar instalador e versão portátil

```powershell
npm run dist
```

O instalador NSIS `.exe` será criado em `electron-dist`. Para gerar os arquivos portáteis descompactados:

```powershell
npm run portable
```

A pasta `electron-dist/win-unpacked` contém o aplicativo e seus recursos. Para distribuir a versão portátil, compacte **todo o conteúdo** dessa pasta em um ZIP. Não distribua apenas o executável principal: o backend e os recursos Electron precisam permanecer ao lado dele.

## Estrutura

```text
electron/          Processo principal e ponte IPC segura
ui/                Interface Electron e ícones Lucide
assets/            Logo e ícone do aplicativo
backend_service.py Serviço Python que integra o yt-dlp
build-backend.ps1  Compilação do backend em executável Windows
```

## FFmpeg

O instalador inclui FFmpeg/ffprobe 9.1 (Gyan essentials), Deno 2.9.8 e yt-dlp 2026.12.6 com EJS 0.9.0. O build verifica SHA256 dos arquivos de ferramentas antes de empacotar. As versões ficam fixadas no repositório; atualizações do extrator são distribuídas por novas releases. Para atualizar o mecanismo, atualize o Luma. A localização manual de FFmpeg é uma opção avançada; o `ffprobe.exe` correspondente deve estar na mesma pasta.

## Como usar

1. Cole o link do vídeo ou playlist.
2. Escolha **Vídeo** e a resolução máxima, ou **Áudio** (MP3, M4A ou áudio original).
3. Clique no caminho em **Pasta de destino** para escolher outra pasta. O Luma verifica a gravação antes de salvar. Cancelar preserva a pasta anterior. Vídeos e áudios têm preferências independentes; itens já adicionados mantêm seu destino.
4. Clique em **Baixar**. Em modo manual, adicione os itens e clique em **Baixar fila**.
5. Acompanhe análise, download, junção, conversão e salvamento. Porcentagem, velocidade e estimativa aparecem quando conhecidas; a barra animada indica etapas sem estimativa. As porcentagens são por etapa/faixa, podendo reiniciar entre áudio, vídeo e conversão.
6. Ao concluir, clique no caminho do arquivo para abri-lo no Explorador. Em uma falha, leia a ação sugerida e use **Tentar novamente** na fila, ou envie novamente o link.

O vídeo mantém a resolução disponível até o limite escolhido e a taxa de quadros. Quando H.264/yuv420p e AAC já estão presentes, as faixas são copiadas sem recodificar. VP9/AV1, formatos de pixels incompatíveis e áudios diferentes de AAC são convertidos apenas quando necessário. Fontes HDR/10 bits são convertidas para 8 bits; esta versão não implementa tone mapping HDR profissional. Fontes sem áudio permanecem sem áudio. A pausa aplica-se à transferência; durante processamento a interface continua acessível, mas algumas operações internas do FFmpeg só recebem o cancelamento ao terminar a etapa.

## Conteúdo com restrição de idade e sessão do navegador

Confirme primeiro que sua conta consegue assistir ao vídeo no navegador. Marque **Autorizo usar minha sessão do navegador neste download**, escolha o navegador e clique em Baixar. O consentimento é desmarcado após o envio e vale para aquele item ou seleção de playlist, incluindo suas tentativas na mesma sessão do Luma. Fechar o aplicativo encerra essa autorização. Nenhuma sessão é usada automaticamente na próxima abertura.

O yt-dlp lê cookies do perfil padrão do navegador somente após essa autorização. O Luma não exporta cookies, não grava suas cópias nas preferências/histórico e não inclui diagnósticos brutos do extrator em logs. Feche o navegador se a base estiver bloqueada. A criptografia vinculada ao aplicativo do Chrome/Edge/Brave pode impedir a leitura; Firefox é uma alternativa. Sessão expirada, verificação de idade, restrição regional, PO Token e políticas do YouTube podem continuar impedindo o download. Não há garantia de acesso nem remoção de DRM. O uso de uma conta com ferramentas de download pode causar limitação da conta; use a sessão apenas quando necessário. Consulte a [documentação de cookies do yt-dlp](https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies).

## Solução de problemas

| Sintoma | Ação |
| --- | --- |
| Sem permissão, pasta indisponível ou protegida | Escolha uma pasta local gravável no menu lateral. Verifique unidade externa/rede e permissões. |
| Falta de espaço | Libere espaço no destino e na pasta temporária do Windows; a conversão precisa manter origem e saída simultaneamente. |
| Timeout, falha de conexão | Verifique a internet e tente novamente. O extrator já realiza tentativas limitadas. |
| HTTP 403/429, vídeo indisponível | Aguarde, confira o acesso no navegador e instale a release mais recente. Use sessão opcional somente se necessário. |
| FFmpeg/ffprobe ausente ou backend não inicia | Reinstale o Luma completo. Confira bloqueios do administrador/antivírus sem desativar proteções. Não mova executáveis individuais para fora da instalação. |
| Caminho muito longo | Escolha uma pasta mais curta. Títulos são limitados, mas o Windows ainda pode limitar o caminho completo. Espaços e acentos são aceitos. |
| Premiere rejeita mídia | Verifique se o item terminou como MP4. Esta saída usa H.264/AAC; mídia corrompida ou limitações específicas do editor ainda exigem diagnóstico. |

## Validação e automação

Os testes locais são executados com `npm test`. `scripts/smoke_backend.py` valida o backend empacotado fora do checkout, com PATH reduzido, download HTTP de referência, MP4/MP3/M4A, recuperação após HTTP 404 e persistência. `scripts/smoke_ui.cjs` usa Playwright para exercitar o executável e o seletor de pastas (respostas do diálogo simuladas), além de janelas pequenas e erros do renderer.

O workflow [Windows release](.github/workflows/release.yml) compila em `windows-2022`, executa os testes e publica o instalador com SHA256 ao receber uma tag `vX.Y.Z`. Também aceita tags sem prefixo para compatibilidade com 2.8.1. A versão da tag deve coincidir com `package.json`. Apenas o job de publicação tem `contents: write`; o build tem leitura. Execução manual compila sem publicar.

Para preparar uma release: atualize `package.json`/lock, as versões fixadas se necessário e `releases/X.Y.Z.md`; valide, faça commit e envie a tag. Não inclua cookies, perfis ou arquivos de teste nos assets. O empacotamento usa uma lista explícita de recursos.

Ambientes e resultados efetivamente verificados nesta versão estão em [VALIDATION.md](VALIDATION.md). Não foi disponibilizada uma VM de Windows cliente limpa; o runner hospedado é um teste adicional de build e backend, não substitui esse cenário.

## Licença

Este repositório ainda não define uma licença para o código do Luma. Antes de torná-lo público, escolha e adicione uma licença se quiser conceder permissões de uso, cópia ou distribuição. As bibliotecas de terceiros mantêm suas próprias licenças.

Os ícones Lucide usados pela interface são distribuídos sob ISC; os avisos e textos de licença correspondentes estão em [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md).
