# Happier da StreetDev

O [relay oficial com interface web](https://docs.happier.dev/self-hosting/docker)
usará `https://happier.streetdev.com.br`. Os agentes, seus logins e os
repositórios ficam nos dois PCs Windows. O celular controla as sessões pelo
mesmo relay. Use essa URL para **servidor e interface** em todos os clientes.

## Validar antes de publicar

Na raiz do repositório, com Python 3.8+ e Docker Compose v2, execute
`python3 deploy/happier/verificar.py`. O verificador renderiza o Compose com
valores fictícios e testa cada variável obrigatória ausente e vazia. Ele
dispensa o daemon e não inicia a imagem.

Para testar a inicialização, use Bash com Docker local e Compose com `--wait`.
O Docker pode baixar a imagem. O contêiner fica sem rede externa e sem portas
publicadas. Execute o bloco inteiro. A limpeza remove **apenas o projeto
descartável e seu volume**.

```bash
(
  set -eu
  projeto="happier-teste-$(python3 -c 'import uuid; print(uuid.uuid4().hex)')"
  export HANDY_MASTER_SECRET=apenas-para-teste-isolado-sem-dados-reais
  export GITHUB_CLIENT_ID=teste-id GITHUB_CLIENT_SECRET=teste-secret
  export HAPPIER_SERVER_TRUST_PROXY=false
  teste_happier() {
    docker compose --env-file /dev/null -p "$projeto" -f deploy/happier/compose.yaml -f - "$@" <<'YAML'
services: {happier: {network_mode: none, restart: "no"}}
YAML
  }
  trap 'teste_happier down --volumes' EXIT
  teste_happier up -d --wait --wait-timeout 180
  teste_happier exec -T happier curl -fsS http://127.0.0.1:3005/v1/features
)
```

Confira os campos de `/v1/features` abaixo. O teste isolado não valida TLS,
OAuth real nem conectividade entre dispositivos.

## Implantar somente após autorização

1. Confira a disponibilidade do subdomínio, os registros A/AAAA e a ausência
   de outra rota para esse endereço. Aponte o DNS ao proxy do Coolify. Preserve
   o proxy compartilhado e os outros serviços, sem reiniciá-los.
2. Crie uma [OAuth App do GitHub](https://docs.happier.dev/self-hosting/auth-github)
   em **Settings → Developer settings → OAuth Apps**. Use a URL da StreetDev
   como *Homepage URL* e exatamente
   `https://happier.streetdev.com.br/v1/oauth/github/callback` como
   *Authorization callback URL*. Deixe *Device Flow* desligado.
3. No Coolify, crie uma [aplicação Docker Compose via Git](https://coolify.io/docs/applications/builds/docker-compose)
   de [oldboydev/happier-ai](https://github.com/oldboydev/happier-ai).
   Use a branch `feat/happier-coolify` no commit revisado. Desative deploy
   automático e previews de PR. Só mude para `main` após o merge autorizado.
   Defina *Base Directory* como `/deploy/happier` e *Docker Compose Location*
   como `/compose.yaml`.
4. Em [Environment Variables](https://coolify.io/docs/applications/configuration/environment-variables),
   configure os três valores em produção, **somente em runtime**. Bloqueie os
   segredos no painel e guarde uma cópia em cofre. Mantenha [.env.example](.env.example)
   vazio. Nunca grave um `.env` real no repositório nem publique logs, QR codes
   ou saídas de `docker compose config` com credenciais.

   | Variável | Valor |
   | --- | --- |
   | `HANDY_MASTER_SECRET` | Gere 32 bytes aleatórios em hexadecimal no cofre. Preserve o valor entre implantações. |
   | `GITHUB_CLIENT_ID` | Client ID da OAuth App |
   | `GITHUB_CLIENT_SECRET` | Client secret da mesma OAuth App |

5. Em *Domains*, selecione `happier` e configure
   `https://happier.streetdev.com.br:3005`. O sufixo indica a porta interna
   ao Coolify. Remova domínios gerados para essa aplicação e use HTTPS em 443
   nos clientes. Não publique a porta 3005 no host. Preserve o upgrade de
   [WebSocket em `/v1/updates`](https://docs.happier.dev/self-hosting/env).
   `HAPPIER_SERVER_TRUST_PROXY` começa como `false`, o que pode agrupar limites
   por IP. Para distinguir clientes, informe somente o IP interno verificado
   do proxy que saneia os cabeçalhos. Evite `true` e a sub-rede compartilhada.
6. Confira no Compose carregado uma única instância de
   `happierdev/relay-server:stable` fixada por digest, SQLite e arquivos em
   `happier-data:/data`, 1 vCPU, 1 GiB e rotação de logs. Acione **Deploy**
   manualmente e aguarde o estado saudável.

## Validar o acesso e parear

1. Confira o certificado HTTPS, a interface em `/` e HTTP 200 em `/ready`.
   Em `GET /v1/features`, confira os campos sob `capabilities`.

   | Campo | Esperado |
   | --- | --- |
   | `server.canonicalServerUrl` e `server.webappUrl` | `https://happier.streetdev.com.br` |
   | `oauth.providers.github.configured` | `true` |
   | `auth.login.requiredProviders` | `["github"]` |
   | `auth.providers.github.restrictions.usersAllowlist` | `true` |
   | `auth.signup.methods` | Apenas `github` habilitado, `anonymous` desabilitado |
   | `encryption.storagePolicy` | `required_e2ee` |

2. No navegador do PC A, confirme que não há cadastro anônimo. Teste a
   recusa de outro login GitHub com uma conta de teste autorizada
   (`403 not-eligible`). Use **Continue with GitHub** uma única vez com
   `oldboydev` e confirme o retorno à StreetDev. Guarde a **Secret Key**
   da conta em cofre separado do servidor. Nem o GitHub nem o backup de
   `/data` recuperam essa chave.
3. No [aplicativo móvel](https://docs.happier.dev/getting-started/get-the-apps),
   confira se o relay selecionado é `https://happier.streetdev.com.br`.

   - **Celular já conectado à conta da StreetDev** — mantenha o login.
     Após parear o PC, confira **Máquinas** e abra uma sessão de teste. O leitor
     para vincular dispositivos ou terminais rejeita o QR de **Adicionar
     seu telefone** com a mensagem “URL de autenticação inválida”.
   - **Celular sem sessão** — no PC A, abra **Configurações → Adicionar
     seu telefone**. No celular, use **Restaurar conta** para ler esse QR.
     Se aparecer um código de confirmação, compare-o nos dois dispositivos
     e aprove o pedido no PC A.
   - **Novo navegador no PC B** — selecione o mesmo relay e restaure a
     conta aprovando o QR pelo celular. Para [recuperar o acesso](https://docs.happier.dev/accounts/device-linking-and-restore)
     sem um aparelho conectado, use **Restore with Secret Key Instead**.

4. Em cada PC Windows, instale e autentique o agente local. Instale a
   [CLI oficial](https://docs.happier.dev/apps/cli) e escolha o relay próprio
   se o instalador perguntar. Os comandos abaixo foram testados na versão
   0.2.28. No PowerShell do usuário que executará o agente, confira se o
   perfil ativo é `StreetDev` e se ambas as URLs apontam para o domínio próprio.

   ```powershell
   happier server add --name StreetDev --server-url https://happier.streetdev.com.br --webapp-url https://happier.streetdev.com.br --use
   happier server current
   happier --server StreetDev auth status
   ```

5. Se a autenticação estiver pendente, execute o comando abaixo. Confira o
   servidor e a máquina antes de aprovar cada terminal pelo celular. O QR é
   confidencial.

   ```powershell
   happier --server StreetDev auth login --method mobile --no-open --wait-timeout 900
   ```

   Confirme a autenticação e confira as sessões ativas.

   ```powershell
   happier --server StreetDev auth status
   happier --server StreetDev daemon list
   ```

6. Confira o Agendador de Tarefas do Windows. Se houver serviço de outro
   perfil ou tarefa padrão do Happier, pare para revisar sem sobrescrever
   nada. Se o serviço StreetDev já estiver instalado, pule para a verificação.
   Caso contrário, instale o serviço para iniciar no login deste usuário.
   Se houver daemon manual, acrescente `--takeover` apenas depois de confirmar
   que não há sessões ativas.

   ```powershell
   happier --server StreetDev service install --instance StreetDev --mode user --autostart at-login
   ```

   Verifique o serviço e os daemons agora e no próximo login do Windows.

   ```powershell
   happier --server StreetDev service status --instance StreetDev
   happier daemon status --all
   ```

   Confira os dois PCs online com nomes distintos e sem daemon na Happier
   Cloud. Mantenha os PCs acordados e os usuários conectados durante o acesso
   remoto.

7. Para o [Codex](https://docs.happier.dev/agents/codex), use a CLI gerenciada
   pelo Happier. Ela tem ciclo de atualização próprio. A pasta `current` mantém
   o mesmo caminho quando a Microsoft Store troca a versão do aplicativo.
   No PowerShell do usuário, com o diretório padrão do Happier, execute o
   bloco abaixo. Antes de substituir um caminho personalizado, confira seu
   valor atual. Se a CLI gerenciada já existe, pule a instalação.

   ```powershell
   $cli = Join-Path $HOME '.happier\tools\providers\codex\current\bin\codex.exe'
   if (-not (Test-Path -LiteralPath $cli -PathType Leaf)) {
       happier --server StreetDev install provider codex
       if ($LASTEXITCODE -ne 0) { throw 'Instalação do Codex falhou.' }
   }
   if (-not (Test-Path -LiteralPath $cli -PathType Leaf)) { throw 'CLI gerenciada ausente.' }
   & $cli --version
   if ($LASTEXITCODE -ne 0) { throw 'Falha ao executar a CLI gerenciada.' }
   [Environment]::SetEnvironmentVariable('HAPPIER_CODEX_PATH', $cli, 'User')
   $env:HAPPIER_CODEX_PATH = $cli
   ```

   Para o Claude, se necessário, aponte `HAPPIER_CLAUDE_PATH` para o executável
   local verificado. Sem sessões em andamento, execute
   `happier --server StreetDev service restart --instance StreetDev`.
   Abra uma sessão em pasta descartável e confira a resposta no cliente web.
   Para reverter, restaure o valor anterior da variável do usuário, abra um
   novo terminal e reinicie o serviço quando estiver ocioso.

## Várias contas do Codex

O login GitHub autoriza acesso à StreetDev. As assinaturas ChatGPT são
selecionadas por sessão. **Native** usa o login local de cada máquina.
Em **Configurações → Serviços conectados → Compartilhamento de estado do
provedor**, localize **Codex**. Selecione **Manter configuração isolada**
e desligue **Compartilhamento de sessões e estado do Codex**. Isso separa
o estado local do provedor. O histórico do Happier continua na mesma conta
da StreetDev.

Para escolher as mesmas contas nos dois PCs, use um perfil de
[serviços conectados](https://docs.happier.dev/accounts/connected-services)
por conta OpenAI. Confira primeiro os perfis existentes em **Serviços
conectados**. Autorize somente os que faltarem, uma vez na conta da StreetDev.
O exemplo usa `secundaria` e `conta2`. Confirme o domínio próprio e a exigência
de E2EE. Execute um comando de conexão por vez. Digite o código temporário
na OpenAI com a conta correspondente. Não compartilhe o código nem copie
`auth.json`.

```powershell
happier --server StreetDev server current
happier --server StreetDev connect codex --device --profile secundaria
happier --server StreetDev connect codex --device --profile conta2
```

Em **Iniciar nova sessão**, confira a máquina e a pasta, selecione **Codex**
e abra **Auth CLI**. Em **Codex da OpenAI**, selecione o perfil pelo nome
e confira o e-mail antes de enviar. Para usar a outra conta em paralelo,
abra outra sessão e escolha o segundo perfil. **Autenticação nativa do
backend** usa o login local, que pode variar de um PC para o outro.

Na CLI, abra um terminal em cada pasta de trabalho e execute um dos
comandos em cada terminal. Substitua os nomes pelos perfis autorizados.
Um identificador explícito inexistente deve impedir a abertura da sessão.

```powershell
happier --server StreetDev codex --auth cs:openai-codex:profile:secundaria
happier --server StreetDev codex --auth cs:openai-codex:profile:conta2
```

Para usar o login local, execute `happier --server StreetDev codex --auth native`.
Evite grupos com troca automática se precisar manter a conta escolhida.
A seleção de contas não restringe o acesso aos arquivos do mesmo usuário Windows.

### Verificar os perfis no Windows

Dois perfis podem usar a mesma assinatura. Antes de confirmar contas
distintas, confira o login e o espaço de trabalho na OpenAI. Na autorização
do segundo perfil, selecione **Usar outra conta** se o navegador oferecer a
conta já conectada. Não publique identificadores pessoais nos testes.

Se o chat funcionar mas a leitura de arquivos retornar `blocked by policy`,
confira o modo de [sandbox do Windows](https://developers.openai.com/codex/windows/).
No perfil isolado, o Codex pode iniciar sem a configuração local. Na CLI
0.180.0, teste o MXC antes de criar a configuração. Execute em uma pasta
de teste, com o perfil e a instância corretos. O exemplo usa o diretório
padrão do Happier 0.2.28 e um perfil individual.

```powershell
$cli = [Environment]::GetEnvironmentVariable('HAPPIER_CODEX_PATH', 'User')
if (-not $cli -or -not (Test-Path -LiteralPath $cli -PathType Leaf)) { throw 'Verifique a CLI.' }
& $cli -c 'windows.sandbox="mxc"' sandbox --include-managed-config --permission-profile ':read-only' -- "$env:WINDIR\System32\cmd.exe" /d /c echo MXC_OK
if ($LASTEXITCODE -ne 0) { throw 'MXC indisponível. Confira a política do computador.' }
$base = Join-Path $HOME '.happier\servers\StreetDev\daemon\connected-services\homes\openai-codex'
$perfil = Join-Path $base 'secundaria\codex\codex-home'
$config = Join-Path $perfil 'config.toml'
if (-not (Test-Path -LiteralPath $perfil -PathType Container)) { throw 'Confira o perfil criado pelo Happier.' }
if (Test-Path -LiteralPath $config) { throw 'Preserve a configuração existente.' }
New-Item -ItemType File -Path $config -Value ("[windows]`r`n" + 'sandbox = "mxc"' + "`r`n")
```

Repita a verificação do sandbox para cada perfil isolado em cada PC.
Substitua `secundaria` no caminho pelo perfil em teste. Preserve qualquer
`config.toml` existente.

Para testar o contexto das conversas, crie duas pastas descartáveis com
um arquivo `prova.txt` em cada uma. Escreva somas diferentes nos arquivos.
Abra as duas sessões em modo somente leitura, uma por perfil e pasta.
Peça a cada sessão que leia o arquivo e responda com a soma. Em seguida,
peça a ambas que adicionem 17 ao resultado anterior sem reler o arquivo.
Confira os dois resultados de cada conversa e encerre somente as provas.
Esse teste verifica o contexto de cada sessão. A confirmação de contas
distintas depende da verificação dos logins acima.

## Privacidade

- A [criptografia ponta a ponta](https://docs.happier.dev/security) protege
  as conversas. O relay vê metadados de sincronização. Não crie
  [links públicos](https://docs.happier.dev/accounts/session-sharing).
  Eles permitem leitura a quem receber a URL mesmo com o cadastro restrito.
- O Compose desativa ping da instância, Sentry central, relatórios de bugs,
  planos e ofertas de apoio. Nos [clientes oficiais](https://docs.happier.dev/legal/privacy),
  desligue **Analytics** e **Crash reports** em **Settings → Account → Privacy**.
- Deixe voz, [push](https://docs.happier.dev/extras/notifications-setup) e
  integrações opcionais desligadas até revisar os destinos. O texto das
  notificações dos PCs pode passar por Expo, Apple ou Google sem criptografia
  ponta a ponta. GitHub OAuth e os provedores dos agentes continuam externos.

## Aceite após o deploy

- [ ] Verifique o upgrade WebSocket (HTTP 101) e que interface, API e
      conexões em tempo real usam o domínio próprio. Repita os testes com o
      acesso à Happier Cloud bloqueado nos clientes de teste.
- [ ] Em pastas descartáveis, abra uma sessão no PC A e outra no B. Pelo
      navegador do A, peça ao B que crie `teste-b.txt`. Faça o inverso com
      `teste-a.txt`. Confirme localmente que cada arquivo só existe no destino.
- [ ] Desligue o Wi-Fi do celular. Pela rede móvel, acompanhe ambos os chats,
      envie comandos distintos e aprove ou negue uma solicitação de teste.
      Confira que as respostas ficam nas sessões corretas.
- [ ] Reinicie apenas o relay. Confira reconexão, histórico legível, máquinas
      pareadas, volume montado e consumo de CPU, RAM e disco na VPS.

## Backup, atualização e reversão

Antes de atualizar, registre o commit, digest, nome real do volume no Coolify
e referência dos segredos no cofre. Pare apenas o Happier. Copie **todo o
volume** com o SQLite parado, preservando permissões e proprietários. Cifre a
cópia, guarde-a fora da VPS e teste a restauração em volume isolado. Valide o
novo digest com dados sintéticos antes de trocar a imagem.

Se houver falha, pare o Happier e preserve o volume atual. Restaure o backup
anterior em volume vazio e monte-o em `/data` com o commit, digest e chave
mestra correspondentes. Uma migração pode impedir o uso do banco novo com a
imagem antiga. Confirme a montagem antes de iniciar e repita o aceite. A
restauração retorna os dados à hora da cópia. Nunca use `down --volumes`
em produção.
