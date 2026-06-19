# Guia de acesso: localhost, rede local e internet

Este sistema agora tem dois modos de execução:

1. **Modo privado / localhost**: só abre no computador que está rodando o sistema.
2. **Modo rede local**: abre para outros computadores/celulares conectados na mesma rede.

---

## 1. Rodar somente neste computador

### Windows

Execute:

```txt
start_windows.bat
```

Acesse:

```txt
http://127.0.0.1:5000
```

---

## 2. Rodar para outros PCs da mesma rede

### Windows

Execute:

```txt
start_rede_local_windows.bat
```

O sistema vai mostrar no terminal um ou mais endereços parecidos com:

```txt
http://192.168.0.10:5000
```

Nos outros computadores da empresa, abra esse endereço no navegador.

### Se não abrir nos outros PCs

No computador que está rodando o sistema, clique com o botão direito em:

```txt
liberar_firewall_windows_admin.bat
```

Depois escolha:

```txt
Executar como administrador
```

Isso libera a porta 5000 no Firewall do Windows.

---

## 3. Acesso de funcionários fora da empresa

GitHub não é servidor de aplicação para esse sistema. Ele serve para guardar e versionar o código.

Para acessar de fora da rede, existem 3 caminhos:

### Opção A — Mais simples e segura para começar: Tailscale

Use quando você quer que apenas sua equipe acesse o sistema, sem publicar para qualquer pessoa na internet.

Resumo:

1. Instale o Tailscale no computador/servidor onde o sistema vai rodar.
2. Instale o Tailscale nos computadores dos funcionários.
3. Entre todos na mesma conta/equipe Tailscale.
4. Rode o sistema com `start_rede_local_windows.bat`.
5. Os funcionários acessam pelo IP/nome Tailscale da máquina + porta 5000.

Exemplo:

```txt
http://nome-do-servidor:5000
```

ou

```txt
http://100.x.x.x:5000
```

### Opção B — Cloudflare Tunnel

Use se quiser colocar um domínio, por exemplo:

```txt
https://os.suaempresa.com.br
```

Vantagem: não precisa abrir porta no roteador.

Resumo:

1. Tenha uma conta Cloudflare e domínio configurado.
2. Instale o `cloudflared` na máquina do sistema.
3. Crie um túnel apontando para `http://localhost:5000`.
4. Configure o domínio/subdomínio.

### Opção C — Servidor/VPS com Docker

Use quando quiser uma solução mais estável e profissional 24h por dia.

Arquivos já preparados:

```txt
Dockerfile
docker-compose.yml
```

Com Docker instalado, rode:

```bash
docker compose up -d --build
```

O sistema ficará disponível na porta 5000 do servidor.

---

## 4. GitHub

O GitHub é recomendado para:

- guardar o código com segurança;
- controlar versões;
- permitir que outra pessoa continue o desenvolvimento;
- conectar o projeto depois com uma hospedagem.

Não coloque o banco real da empresa no GitHub.

O arquivo `.gitignore` já foi criado para evitar enviar:

```txt
.venv/
instance/*.sqlite3
.env
__pycache__/
```

### Comandos básicos para subir o código

Na pasta do projeto:

```bash
git init
git add .
git commit -m "Sistema inicial de ordem de serviço"
git branch -M main
git remote add origin URL_DO_SEU_REPOSITORIO
git push -u origin main
```

---

## 5. Observações importantes

- Para uso real com vários funcionários, troque a senha padrão `admin123`.
- Não deixe o sistema exposto publicamente sem senha forte, HTTPS e controle de acesso.
- SQLite funciona bem para começar, mas para muitos usuários simultâneos o ideal futuramente é migrar para PostgreSQL.
- Para acesso fora da empresa, prefira Tailscale ou Cloudflare Tunnel antes de abrir portas no roteador.
