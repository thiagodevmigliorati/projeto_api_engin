# 📊 API Tesouro Direto - Gerenciamento e Comparação de Transações (CRUD + JWT)

Uma API completa e segura construída com **FastAPI** e **SQLite** para gerenciar, consultar e comparar transações de títulos do Tesouro Direto (**Vendas** e **Resgates**), com autenticação via **JWT (JSON Web Token)**.

---

## 🌟 Recursos Principais

* 🔐 **Autenticação JWT:** Login com geração de token de acesso (Bearer Token).
* 🧾 **CRUD Completo:** Criação, leitura, atualização e remoção de transações.
* 📈 **Consultas Avançadas:** Histórico detalhado e agrupado por ano.
* ⚖️ **Comparações Dinâmicas:** Compare múltiplos títulos (por número) em um período.
* 📅 **Filtros Flexíveis:** Busque por data inicial, final e tipo de operação.
* 🧮 **Agrupamentos Personalizados:** Opção `group_by=ano` para somar valores por ano.
* 💡 **Documentação Interativa:** Interface automática do **Swagger UI**.

---

## ⚙️ Instalação e Configuração

### 1. Pré-requisitos

* Python **3.8+**
* Git (opcional)
* Pip (gerenciador de pacotes)

### 2. Clonar o Repositório

```bash
git clone https://github.com/thiagodevmigliorati/projeto_api_engin.git
cd projeto_api_engin
```

### 3. Criar Ambiente Virtual e Instalar Dependências

```bash
python -m venv venv
venv\Scripts\activate       # Windows
# source venv/bin/activate  # Linux/macOS

pip install -r requirements.txt
```

### 4. Estrutura do Banco de Dados

O banco **SQLite** (`tesouro_direto_transformado_v3_db.sqlite`) é gerenciado por funções no módulo `database.py`.

> ⚠️ Caso o arquivo não exista, ele será criado automaticamente, mas é necessário ter o script SQL para criar a tabela `transacoes_tesouro_final` com as colunas esperadas (`id`, `Nº`, `Período`, `Tipo_Operacao`, `Titulo_Acao`, `Valor_Transacao`, etc.).

---

## 🚀 Execução do Projeto

Inicie o servidor com o **uvicorn**:

```bash
uvicorn main:app --reload
```

A API estará acessível em:

| Recurso                     | URL                           |
| --------------------------- | ----------------------------- |
| **API Base**                | `http://127.0.0.1:8000/`      |
| **Documentação Swagger UI** | `http://127.0.0.1:8000/docs`  |
| **Documentação Redoc**      | `http://127.0.0.1:8000/redoc` |

---

## 🔑 Autenticação JWT

Antes de acessar os endpoints protegidos, é necessário obter um **token JWT**.

### 🔹 Endpoint: Login

|  Método  | Endpoint | Descrição                                            |
| :------: | -------- | ---------------------------------------------------- |
| **POST** | `/login` | Autentica o usuário e retorna o token de acesso JWT. |

**Exemplo de requisição (form-data):**

```bash
username=admin
password=12345
```

**Resposta:**

```json
{
  "access_token": "<seu_token_aqui>",
  "token_type": "bearer"
}
```

Use o token retornado em cada requisição autenticada no cabeçalho:

```
Authorization: Bearer <token>
```

---

## 🛠️ Endpoints Principais

### 🧩 CRUD de Transações

| Método     | Endpoint                      | Descrição                                   | Requer Token |
| :--------- | ----------------------------- | ------------------------------------------- | :----------: |
| **POST**   | `/titulo_tesouro`             | Adiciona uma nova transação.                |       ✅      |
| **PUT**    | `/titulo_tesouro/{titulo_id}` | Atualiza uma transação existente pelo `id`. |       ✅      |
| **DELETE** | `/titulo_tesouro/{titulo_id}` | Remove uma transação pelo `id`.             |       ✅      |

**Modelo de criação (`TituloCreate`):**

```json
{
  "numero": 101,
  "categoria_titulo": "Tesouro IPCA+ 2029",
  "mês": 5,
  "ano": 2025,
  "ação": "Vendas",
  "valor": 1500.75
}
```

---

### 📚 Consultas e Histórico

|  Método | Endpoint                          | Descrição                                   | Parâmetros                                              | Requer Token |
| :-----: | --------------------------------- | ------------------------------------------- | ------------------------------------------------------- | :----------: |
| **GET** | `/titulo_tesouro/{titulo_numero}` | Retorna o histórico detalhado de um título. | `data_inicio`, `data_fim`, `group_by=ano`               |       ✅      |
| **GET** | `/titulos_periodo`                | Lista transações dentro de um período.      | `data_inicio`, `data_fim`, `titulos[]`, `tipo_operacao` |       ✅      |

**Exemplo:**

```bash
GET /titulo_tesouro/101?group_by=ano
```

**Resposta agrupada por ano:**

```json
[
  {
    "Ano": 2024,
    "Titulo_Acao": "Tesouro IPCA+ 2029",
    "Tipo_Operacao": "Vendas",
    "Soma_Valores": 15000.0
  }
]
```

---

### ⚖️ Comparação de Títulos

|  Método | Endpoint                    | Descrição                                       | Parâmetros                                       | Requer Token |
| :-----: | --------------------------- | ----------------------------------------------- | ------------------------------------------------ | :----------: |
| **GET** | `/titulo_tesouro/comparar/` | Compara Vendas e Resgates de múltiplos títulos. | `ids`, `data_inicio`, `data_fim`, `group_by=ano` |       ✅      |

**Exemplo:**

```bash
GET /titulo_tesouro/comparar/?ids=101&ids=202&group_by=ano
```

**Resposta (exemplo simplificado):**

```json
[
  {
    "Ano": 2024,
    "valores": [
      { "id": 101, "categoria_titulo": "Tesouro IPCA+ 2029", "valor_venda": 5000.0, "valor_resgate": 2000.0 },
      { "id": 202, "categoria_titulo": "Tesouro Selic 2026", "valor_venda": 8000.0, "valor_resgate": 1000.0 }
    ]
  }
]
```

---

## 🧠 Observações Importantes

* 🔒 Todos os endpoints (exceto `/login`) requerem **Bearer Token JWT**.
* ⚙️ O token expira conforme o tempo configurado (`ACCESS_TOKEN_EXPIRE_MINUTES`).
* 🧱 O script persistencia_inicial.py deve ser executado antes da primeira inicialização para criar o banco SQLite.
* 🗃️ As funções de banco de dados estão em `database.py` e precisam implementar:

  * `insert_titulo()`
  * `update_titulo()`
  * `delete_titulo()`
  * `get_titulo_history()`
  * `get_comparison_data()`
  * `get_titulos_por_periodo()`

---

## 🧑‍💻 Desenvolvido por

**Thiago Migliorati**
📧 [thiago.migliorati@outlook.com](mailto:thiago.migliorati@outlook.com)
💻 Projeto: [projeto_api_engin](https://github.com/thiagodevmigliorati/projeto_api_engin)

---
