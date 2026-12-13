# Contas da Aden Library

A biblioteca exige login para abrir o catálogo, as fichas e os arquivos de dados. Sirva o projeto pelo Django em desenvolvimento e pelo Nginx com validação de sessão em produção. Cópias locais dos arquivos e repositórios públicos não têm esse controle de acesso. O Hunting Journal continua no navegador e não é sincronizado com a conta.

## Rodar neste computador

Use o PowerShell 7 na pasta do projeto. O PostgreSQL local do Aden usa a porta 55439 e o diretório `%LOCALAPPDATA%\AdenLibrary\postgres`. O exemplo usa somente os executáveis já instalados do PostgreSQL 17. A instância, os dados e a senha são exclusivos do Aden.

```powershell
Set-Location -LiteralPath 'C:\Gameficação\Projeto'
$pgBin = "$env:LOCALAPPDATA\Hunter\PostgreSQL-17\pgsql\bin"
.\scripts\local-postgres.ps1 -PgBin $pgBin
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8027
```

Em outra instalação, primeiro crie o ambiente com `python -m venv .venv` e rode `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Informe em `$pgBin` o diretório dos binários do PostgreSQL. A primeira execução do script cria o arquivo local `.env` com segredos aleatórios. Se já houver uma configuração, o script não a sobrescreve. Para parar a instância local, use `.\scripts\local-postgres.ps1 -PgBin $pgBin -Stop`.

- [Catálogo](http://127.0.0.1:8027/) · [Entrar](http://127.0.0.1:8027/accounts/login/) · [Criar conta](http://127.0.0.1:8027/accounts/signup/) · [Minha conta](http://127.0.0.1:8027/accounts/)
- O cadastro nativo pede nome opcional, e-mail, senha com 10 ou mais caracteres e confirmação. Após criar a conta, o usuário recebe a confirmação na tela de login. Só a autenticação abre a sessão e encaminha ao catálogo. A configuração segue a fase beta do Hunter, sem envio de e-mail, validação de caixa postal ou recuperação de senha por e-mail.
- Um jogador com conta nativa deve entrar com senha e abrir **My account → Connect Google**. Ele confirma a senha e seleciona uma conta Google verificada com o mesmo e-mail em até cinco minutos. A coincidência de e-mails sozinha não vincula contas.
- Use **Create account → Sign up with Google** para cadastrar o jogador e **Sign in with Google** para entrar. O primeiro cadastro volta à tela de login com a confirmação. O identificador Google determina a conta nos acessos seguintes. O Aden não guarda os tokens de acesso ou atualização.

## Login com o Google

No [Google Auth Platform](https://console.cloud.google.com/auth/clients), configure a marca do Aden, o público e um cliente do tipo **Web application**. Use projetos distintos para teste e produção. Registre o endereço de retorno exato em **Authorized redirect URIs** no projeto do respectivo ambiente.

| Ambiente | Endereço |
|---|---|
| Desenvolvimento local | `http://127.0.0.1:8027/accounts/google/login/callback/` |
| Desenvolvimento local | `http://localhost:8027/accounts/google/login/callback/` |
| Produção | `https://l2.3esltech.com/accounts/google/login/callback/` |

Defina `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET` no ambiente do servidor ou no `.env` privado e reinicie o Django. A ausência de qualquer um dos valores mantém o botão Google desabilitado. Em modo de teste, inclua os e-mails autorizados no público do projeto, quando necessário. Verifique no navegador a criação, a saída, o segundo login e a vinculação de uma conta nativa.

### Configuração do Google Cloud em 13 de dezembro de 2026

- O [projeto Aden Library Dev](https://console.cloud.google.com/auth/clients?project=aden-library-dev) usa o cliente `Aden Library - Web Local` para os dois retornos de desenvolvimento. A conta proprietária foi incluída como testadora. O projeto pede apenas `openid`, `userinfo.email` e `userinfo.profile`.
- A configuração de desenvolvimento fica em `%LOCALAPPDATA%\AdenLibrary\oauth\development.json`. O Django local usa as duas variáveis do Google no `.env` privado. O cadastro por e-mail e senha funciona de forma independente.
- O Google separa os ambientes de teste e produção em [projetos diferentes](https://developers.google.com/identity/protocols/oauth2/policies). As credenciais do Hunter são independentes das do Aden.

- O [projeto Aden Library](https://console.cloud.google.com/auth/clients?project=aden-library) tem ID `aden-library`. O cliente web `Aden Library - Web Production` atende ao domínio público. Seu único retorno é o de produção na tabela acima.
- A página inicial é `https://l2.3esltech.com/`. O domínio autorizado é `3esltech.com`. O aplicativo tem público externo e permanece em teste, com a conta proprietária cadastrada como testadora.
- O projeto solicita apenas `openid`, `userinfo.email` e `userinfo.profile`. O Google confirmou o cadastro do cliente e dos escopos.
- O JSON privado de produção foi guardado fora do repositório, em `%LOCALAPPDATA%\AdenLibrary\oauth\production.json`. No servidor, use os campos `web.client_id` e `web.client_secret` nas variáveis de ambiente correspondentes. Mantenha esse arquivo e os segredos fora da raiz pública e do Git.
- A validação local do redirecionamento HTTPS do Django confirmou cliente, URL de retorno, escopos, estado e PKCE. A troca de código com o Google e a criação de uma sessão no domínio público ainda exigem o serviço publicado.
- Na data da conferência, a página inicial estava no ar, a rota pública `/accounts/login/` devolvia HTTP 404 e a página inicial não tinha links para privacidade e termos. Antes de liberar o login ao público, publique o serviço e os documentos aplicáveis, valide a entrada e a saída com a conta de teste e confira a [verificação de marca](https://developers.google.com/identity/verification/authentication-verification).

## Publicação

- Mantenha o Python, o arquivo `.env`, os certificados, os scripts e o diretório `DataBase` fora da raiz pública. Inclua o arquivo de regras `aden/catalog.nginx` no servidor HTTPS no lugar do antigo bloco estático `location /`. O módulo `auth_request` valida a sessão a cada solicitação privada. A lista pública cobre apenas os recursos de apresentação das telas de acesso. Mantenha a compressão estática sincronizada com a versão publicada.
- Use o modelo `aden/settings.example` para definir as variáveis do serviço com uma chave Django exclusiva. O usuário do PostgreSQL da aplicação deve ter permissões restritas ao Aden. A conexão remota exige `verify-full` e a cadeia de certificados do RDS.
- Confira o banco e as operações com `python manage.py migrate --plan`. Aplique as migrações Django com `python manage.py migrate` no banco `aden_library`. Elas tratam apenas de autenticação e sessões. O DDL do catálogo continua separado.
- Execute `python manage.py check --deploy`. Em Linux, use o servidor WSGI `gunicorn aden.wsgi:application --bind 127.0.0.1:8027`. Encaminhe `/accounts/` para esse serviço via HTTPS, sem cache. Se `DJANGO_TRUST_PROXY=true`, o proxy deve sobrescrever `Host`, `X-Forwarded-Proto` e `X-Real-IP` com valores confiáveis. Mantenha a porta interna privada.
- Para vários processos, defina `ADEN_REDIS_URL` com um cache compartilhado para que os limites de tentativas cubram todos os processos. O modo local usa o cache em memória.

## Testes

A suíte cria um banco temporário no PostgreSQL local e o remove ao terminar. As respostas do Google são simuladas na camada HTTP. Para incluir o percurso no navegador, instale o Chrome e use os comandos abaixo.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
$env:ADEN_BROWSER_TESTS = '1'
.\.venv\Scripts\python.exe manage.py test accounts
```
