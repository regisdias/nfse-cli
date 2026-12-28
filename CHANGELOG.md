# Mudanças

Formato de [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/); versões em [SemVer](https://semver.org/lang/pt-BR/).

## [Não lançado]

<!-- Não escreva aqui: cada mudança vai num fragmento em changelog.d/ (python scripts/fragmentos.py novo). O corte da versão junta os fragmentos. -->

## [0.6.0] - 2026-12-15

### Adicionado
- Sonda de leiaute (`nfse.sondar`, comando `nfse sondar`, ação `sondar` da Lambda): manda à homologação uma DPS
  com a configuração real e `dhEmi` dois dias no futuro; a Sefin valida o esquema antes das regras, então a
  recusa de regra (E0008) quer dizer que o leiaute passou, sem gerar nota. Recusa por esquema (E1235) avisa que a
  Sefin mudou o leiaute antes de a produção mudar também. Série 49999, fora da numeração de quem emite.
  Ver docs/sonda.md.

## [0.5.0] - 2026-12-15

### Corrigido
- Homologação no leiaute **1.02** (NT 009, pacote oficial de esquemas de 08/12/2026): desde 07/12/2026 a produção
  restrita recusa toda DPS com `versao="1.01"` (HTTP 400 `E1235` "The value '1.01' is invalid according to its
  datatype TVerNFSe"). A DPS sai com `versao="1.02"` e é validada contra o pacote `20261208`, que substitui o de
  24/11/2026 (nenhum endpoint da Sefin aceita mais a 1.01 com o conteúdo da NT 009).
- Produção volta ao leiaute 1.01 (pacote `20260209`): o endpoint atual (`/SefinNacional`) segue só com a 1.01
  (NT 004 + NT 007); a 1.02 entrou na produção em 08/12/2026 por um endpoint novo, `/v2`. A virada automática de
  07/12/2026 da 0.4.3 mandaria a produção para um leiaute que ela não aceita.
- `chave_valida` (nota modelo do `configurar`) aceita a chave da 1.02, com 4 posições alfanuméricas.

### Mudado
- `NFSE_LEIAUTE=20261208` leva a produção para a 1.02 pelo endpoint `/v2` (`sefin.url_base`; `Sefin` recebe
  `leiaute`). Saem `VIRADA_PRODUCAO_NT009` e o pacote `20261124`; entra `VERSOES` (versão de cada pacote).

## [0.4.3] - 2026-12-03

### Corrigido
- Leiaute da NT 009 (releases 1 e 2, pacote de esquemas da produção restrita de 24/11/2026): `indDest` saiu do
  grupo `IBSCBS` e vai no `infDPS`, logo depois de `toma`, em toda DPS, com ou sem IBS/CBS (item 2.11). A
  homologação recusava a DPS com HTTP 400 `E1235` "o elemento `infDPS` tem filho `serv` inválido; esperado
  `indDest`". O pacote de 20/10/2026 (só o release 1) saiu: a Sefin não o aceita mais.
- DANFSe e `nfse configurar modelo` leem o destinatário (`dest`, `indDest`) no `infDPS` e, em nota antiga, no
  `IBSCBS`.

### Mudado
- A produção passa sozinha para o leiaute da NT 009 em 07/12/2026, horário de Brasília (`VIRADA_PRODUCAO_NT009`,
  do cronograma oficial dos releases). `NFSE_LEIAUTE=<pacote>` força um pacote se a Sefin mudar a data.
  `LEIAUTE_POR_AMBIENTE` deu lugar a `leiaute_padrao(ambiente, quando)`.

## [0.4.2] - 2026-12-03

### Corrigido
- Consulta da DPS (`GET /dps/{id}`): a URL levava o Id do XML, "DPS" + 42 dígitos, e a Sefin respondia HTTP 400
  E2400 "Identificador mal formado. O ID da DPS deve conter 42 números." Como a emissão consulta antes de
  enviar, toda emissão falhava. Agora a URL leva só os 42 dígitos; `consultar_dps` aceita as duas formas, e
  identificador mal formado é `DadosInvalidos` antes de chamar a Sefin. O atributo `Id` do XML continua com o
  prefixo, como o leiaute exige (TSIdDPS, 45 posições).

## [0.4.1] - 2026-11-24

### Corrigido
- Lambda: HTTP 401/403 da Sefin (corpo HTML, "Access is denied") voltava como `comunicacao`, "Sefin indisponível;
  pode repetir". Agora volta como `acesso`, "Sefin recusou o acesso (certificado); repetir não resolve".
- Lambda: a falha de comunicação vai ao log com o método, o caminho, o status e o começo do corpo da resposta, e
  volta em `detalhe`. Antes o log tinha só o status.

## [0.4.0] - 2026-10-28

### Adicionado
- IR retido pelo tomador (`servico.irrf`, classe `Irrf`): `vRetIRRF` = valor do serviço × alíquota, depois do
  PIS/COFINS no grupo de tributos federais. Retenção de até R$ 10,00 é dispensada (Lei 9.430/1996, art. 67) e a
  nota sai sem ela.
- `nfse configurar modelo` lê o IRRF de uma nota anterior e devolve a alíquota.

## [0.3.0] - 2026-10-28

### Adicionado
- Empresa fora do Simples: PIS/COFINS de apuração própria, sem retenção (`servico.pis_cofins`, classe
  `PisCofins`). A base é o valor do serviço; PIS e COFINS saem das alíquotas.
- Grupo IBS/CBS (`servico.ibs_cbs`, classe `IbsCbs`): CST, classificação tributária e indicador da operação, nos
  dois leiautes (antes e depois da NT 009). A Sefin calcula base e valores.
- `nfse configurar modelo` lê os dois grupos de uma nota anterior.

### Corrigido
- DANFSe: CST e classificação do IBS/CBS não apareciam em notas do leiaute da NT 009.

## [0.2.1] - 2026-10-26

### Corrigido
- Aviso de versão nova: uma consulta que falhava (sem rede, GitHub fora do ar) contava como feita e só voltava a
  tentar no dia seguinte. Agora tenta de novo em uma hora.

## [0.2.0] - 2026-10-26

### Adicionado
- Skill `nfse` para Claude Code, Codex e Antigravity (padrão Agent Skills), com configuração guiada e emissão
  mensal; `nfse skill instalar|remover`.
- `install.sh`: instalação de um comando, só no usuário, e desinstalação.
- `nfse notas`, `nfse arquivar` e `nfse email`: notas já emitidas, XML e PDF na pasta do cliente, rascunho do
  e-mail (Outlook no Mac ou `.eml`).
- Valor e descrição recorrentes por cliente (`[tomadores.<apelido>.recorrente]`), com `{mes}` e `{ano}`.
- E-mail no programa que a pessoa usa: Outlook e Mail (Mac), Thunderbird, Gmail e Outlook na web (mensagem
  preenchida e a pasta do PDF aberta), `.eml`; `nfse programas-de-email`; `nfse email --para` para testar.
- Aviso de versão nova (uma consulta por dia ao GitHub, desligável) e `nfse atualizar`, que atualiza o comando e
  a skill.
- Código de confirmação para produção: `nfse dps --producao` mostra, `nfse emitir --confirmacao` exige.
- `nfse configurar`: certificado (senha direto no Keychain), nota modelo pelo XML, PDF ou chave de acesso, e
  salvar com validação nos esquemas oficiais. Recusa o que ainda não sabe emitir.
- `nfse servico`, `nfse nbs` e `nfse municipio`: busca nas tabelas oficiais (Anexo B e IBGE), embutidas no pacote.
- Função para AWS Lambda (`nfse_lambda`), com certificado no Secrets Manager e empacotamento determinístico.
- Configuração a partir de dicionário (`nfse.config_de_dict`), a mesma para a CLI e a Lambda.
- PDF da nota (DANFSe) gerado a partir do XML, no leiaute da Nota Técnica 008.
- Esquemas da Nota Técnica 009 (homologação) ao lado dos de produção.
- `nfse consultar --serie`, para notas do Emissor Web.

### Corrigido
- O número da DPS é conferido na Sefin antes de usar: com a numeração local perdida, a Sefin devolveria a nota
  antiga no lugar da nova.
- O mesmo XML gera sempre o mesmo PDF (antes, a data de criação mudava o arquivo).
- Senha com acento guardada no Keychain: o `security` devolve em hexadecimal e agora é reconhecida.

## [0.1.0]

### Adicionado
- Biblioteca e linha de comando: montar, assinar, validar e enviar a DPS; consultar e baixar a NFS-e.
