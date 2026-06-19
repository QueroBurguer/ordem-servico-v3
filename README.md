# Sistema de Ordem de Serviço - Virtual Service

Sistema local para gestão de ordens de serviço, com painéis separados para operação, administração e financeiro.

## Login inicial

- Usuário: `admin`
- Senha: `admin123`

> Troque a senha antes de usar com funcionários.

---

## Como rodar somente neste computador

### Windows

1. Extraia o ZIP.
2. Abra a pasta do projeto.
3. Dê dois cliques em:

```txt
start_windows.bat
```

4. Acesse:

```txt
http://127.0.0.1:5000
```

### Linux/Mac

```bash
./start_linux_mac.sh
```

Depois acesse:

```txt
http://127.0.0.1:5000
```

---

## Como rodar para outros PCs da mesma rede

### Windows

Dê dois cliques em:

```txt
start_rede_local_windows.bat
```

O terminal vai mostrar endereços como:

```txt
http://192.168.0.10:5000
```

Use esse endereço nos outros computadores/celulares conectados na mesma rede.

Se outro PC não conseguir abrir, execute como administrador:

```txt
liberar_firewall_windows_admin.bat
```

### Linux/Mac

```bash
./start_rede_local_linux_mac.sh
```

---

## Guia para acesso externo / funcionários fora da empresa

Leia:

```txt
GUIA_ACESSO_REDE_E_INTERNET.md
```

Resumo:

- **GitHub**: guarda o código, mas não hospeda esse sistema Python/Flask sozinho.
- **Tailscale**: melhor caminho inicial para equipe acessar de fora com segurança.
- **Cloudflare Tunnel**: bom para usar domínio sem abrir porta no roteador.
- **VPS/Docker**: opção mais profissional para ficar online 24h.

---

## O que existe nesta versão

### Painel Operacional

- Dashboard operacional
- Agenda com visualização Calendário / Diário / Lista
- Ordens de Serviço
- Nova OS
- Detalhe da OS
- Checklist
- Status e prioridades
- Comentários e histórico
- Relatórios operacionais

### Painel Administrativo

Focado em cadastros e padronização, sem exibir OS:

- Clientes
- Equipamentos por cliente
- Técnicos
- Tipos de tarefas
- Checklists padrão
- Configurações da empresa

### Painel Financeiro

Separado do operacional:

- Valor previsto no mês
- Valor finalizado
- Valor em aberto
- Ticket médio
- Resumo mensal
- Receita por cliente
- Valores previstos por OS aberta

---

## Banco de dados

O sistema usa SQLite local. O arquivo fica em:

```txt
instance/ordens_servico.sqlite3
```

Para reiniciar os dados de exemplo, apague a pasta `instance` e execute novamente o sistema.

---

## Arquivos adicionados para rede/hospedagem

```txt
serve.py
start_rede_local_windows.bat
start_rede_local_linux_mac.sh
liberar_firewall_windows_admin.bat
GUIA_ACESSO_REDE_E_INTERNET.md
Dockerfile
docker-compose.yml
.gitignore
```

---

## Observação

Esta versão não conecta com a Auvo. Ela implementa uma estrutura própria inspirada em fluxo profissional de gestão de atendimento técnico.
