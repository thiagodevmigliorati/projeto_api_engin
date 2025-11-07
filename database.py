# database.py
import sqlite3
from typing import List, Dict, Any, Optional
import datetime

# Nome do seu banco de dados criado
DB_NAME = 'tesouro_direto_transformado_v3_db.sqlite'
TABLE_NAME = 'transacoes_tesouro_final'

def get_db_connection():
    """Retorna uma conexão com o banco de dados."""
    conn = sqlite3.connect(DB_NAME)
    # Configura o sqlite3 para retornar linhas como dicionários (útil para APIs)
    conn.row_factory = sqlite3.Row
    return conn

def execute_query(query: str, params: tuple = ()) -> List[Dict[str, Any]]:
    """Função utilitária para executar consultas SELECT."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    
    # Converte as linhas (sqlite3.Row) em dicionários padrão
    results = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return results

def execute_dml(query: str, params: tuple = ()) -> int:
    """Função utilitária para executar DML (INSERT, UPDATE, DELETE)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    conn.commit()
    rows_affected = cursor.rowcount
    conn.close()
    return rows_affected

def get_max_id() -> int:
    """Obtém o maior ID existente para inserção de novo registro."""
    result = execute_query(f"SELECT MAX(id) FROM {TABLE_NAME}")
    return result[0]['MAX(id)'] if result and result[0]['MAX(id)'] is not None else 0

# --- Funções CRUD específicas para a API (usando o modelo de dados longo) ---

def insert_titulo(data: dict) -> Dict[str, Any]:
    """Insere um novo título no banco e retorna o registro."""
    
    # 1. Simula um novo ID para a inserção (chave primária)
    new_id = get_max_id() + 1
    
    # 2. Converte mês e ano para o formato esperado pelo campo 'Período'
    # Assumindo que Período deve ser o primeiro dia do mês/ano
    periodo_str = f"{data['ano']}-{data['mês']:02d}-01"
    
    # Adiciona a verificação do campo 'numero' (Nº)
    if 'numero' not in data:
        raise ValueError("O campo 'numero' (Nº) é obrigatório para a inserção.")

    query = f"""
    INSERT INTO {TABLE_NAME} (
        id, "Nº", Período, Tipo_Operacao, Titulo_Acao, Valor_Transacao, Data_Atualizacao
    ) VALUES (?, ?, ?, ?, ?, ?, DATE('now'))
    """
    params = (
        new_id,
        data['numero'], 
        periodo_str,
        data['ação'].capitalize(), # Venda ou Resgate
        data['categoria_titulo'],
        data['valor']
    )
    
    execute_dml(query, params)
    
    # Retorna o registro recém-criado
    return execute_query(f"SELECT * FROM {TABLE_NAME} WHERE id = ?", (new_id,))[0]


def delete_titulo(titulo_id: int) -> int:
    """Remove um título pelo ID."""
    query = f"DELETE FROM {TABLE_NAME} WHERE id = ?"
    return execute_dml(query, (titulo_id,))

def update_titulo(titulo_id: int, updates: dict) -> int:
    """Atualiza um título específico pelo ID."""
    set_clauses = []
    params = []
    
    # Permite a atualização do campo Nº
    if updates.get('numero') is not None:
        set_clauses.append("\"Nº\" = ?") # O nome da coluna precisa de aspas por causa do 'º'
        params.append(updates['numero'])
    
    # Trata os campos opcionais (mês, ano) para atualizar o 'Período'
    if updates.get('mês') is not None or updates.get('ano') is not None:
        # Tenta obter os dados existentes para garantir que o Período seja totalmente reconstruído
        existing_data = execute_query(f"SELECT Período FROM {TABLE_NAME} WHERE id = ?", (titulo_id,))
        if not existing_data:
            return 0 # Não encontrado

        existing_date = datetime.datetime.strptime(existing_data[0]['Período'].split(" ")[0], '%Y-%m-%d')
        
        ano = updates.get('ano') if updates.get('ano') is not None else existing_date.year
        mes = updates.get('mês') if updates.get('mês') is not None else existing_date.month
        
        periodo_str = f"{ano}-{mes:02d}-01"
        set_clauses.append("Período = ?")
        params.append(periodo_str)

    if updates.get('ação') is not None:
        set_clauses.append("Tipo_Operacao = ?")
        params.append(updates['ação'].capitalize())
        
    if updates.get('valor') is not None:
        set_clauses.append("Valor_Transacao = ?")
        params.append(updates['valor'])
        
    # Adiciona a data de atualização
    set_clauses.append("Data_Atualizacao = DATE('now')")

    if not set_clauses:
        return 0 # Nada para atualizar

    query = f"UPDATE {TABLE_NAME} SET {', '.join(set_clauses)} WHERE id = ?"
    params.append(titulo_id)
    
    return execute_dml(query, tuple(params))

def get_titulo_history(titulo_numero: int, data_inicio: Optional[str] = None, data_fim: Optional[str] = None, group_by_ano: bool = False) -> List[Dict[str, Any]]:
    """
    Busca o histórico de um título pelo Nº (Número do título), opcionalmente filtrando 
    por datas e agrupando a soma dos valores por ano.
    """
    
    # 1. Consulta Base
    if group_by_ano:
        # Consulta para Agrupamento por Ano
        query = f"""
        SELECT 
            CAST(strftime('%Y', Período) AS INTEGER) AS Ano,
            Titulo_Acao,
            Tipo_Operacao,
            SUM(Valor_Transacao) AS Soma_Valores
        FROM {TABLE_NAME}
        WHERE "Nº" = ?
        """
    else:
        # Consulta de Histórico Detalhado
        query = f"SELECT * FROM {TABLE_NAME} WHERE \"Nº\" = ?"
        
    params = [titulo_numero]
    where_clauses = []

    # 2. Filtragem por Período
    # NOTA: Os filtros de data são aplicados no campo 'Período', que está em formato SQLite
    if data_inicio:
        where_clauses.append("Período >= ?")
        params.append(data_inicio)
    
    if data_fim:
        where_clauses.append("Período <= ?")
        params.append(data_fim)

    # 3. Construção da Query Final
    if where_clauses:
        # Adiciona os filtros de data à cláusula WHERE existente (que já tem 'WHERE "Nº" = ?')
        query += " AND " + " AND ".join(where_clauses)
        
    if group_by_ano:
        # Aplica o agrupamento e ordenação
        query += " GROUP BY Ano, Titulo_Acao, Tipo_Operacao ORDER BY Ano"
    else:
        # Se não houver agrupamento, apenas ordena por período
        query += " ORDER BY Período ASC"
    
    return execute_query(query, tuple(params))

def get_comparison_data(
    titulo_numeros: List[int], 
    data_inicio: Optional[str] = None, 
    data_fim: Optional[str] = None, 
    group_by_ano: bool = False
) -> List[Dict[str, Any]]:
    """
    Busca e pivota o histórico de Vendas e Resgates para múltiplos títulos 
    (pela coluna 'Nº'), permitindo comparação.
    """
    
    if not titulo_numeros:
        return []

    # Cria placeholders para a cláusula IN
    placeholders = ", ".join(["?"] * len(titulo_numeros))
    
    # Parâmetros iniciais: os números dos títulos
    params = list(titulo_numeros)
    
    # Configura a cláusula WHERE para o período
    where_periodo_clause = ""
    # Se data_inicio ou data_fim não forem fornecidas, usamos datas default extremas
    start_date = data_inicio if data_inicio else "1900-01-01"
    end_date = data_fim if data_fim else "2100-12-31"
    
    where_periodo_clause = "AND T1.Período BETWEEN ? AND ?"
    params.extend([start_date, end_date])
    
    # 1. Montagem do SELECT/GROUP BY
    if group_by_ano:
        select_group_cols = "CAST(strftime('%Y', Período) AS INTEGER) AS Ano"
        group_by_cols = "Ano, T1.\"Nº\", T1.Titulo_Acao"
        order_by_cols = "Ano, T1.\"Nº\""
    else:
        # Padrão: Agrupamento por Ano e Mês (Período)
        select_group_cols = "CAST(strftime('%Y', Período) AS INTEGER) AS Ano, CAST(strftime('%m', Período) AS INTEGER) AS Mes"
        group_by_cols = "Ano, Mes, T1.\"Nº\", T1.Titulo_Acao"
        order_by_cols = "Ano, Mes, T1.\"Nº\""

    query = f"""
    SELECT
        {select_group_cols},
        T1."Nº" AS Titulo_Numero, -- <--- ALTERAÇÃO: Nome de coluna limpo para evitar problemas de char
        T1.Titulo_Acao,
        SUM(CASE WHEN T1.Tipo_Operacao = 'Vendas' THEN T1.Valor_Transacao ELSE 0 END) AS Valor_Venda,
        SUM(CASE WHEN T1.Tipo_Operacao = 'Resgates' THEN T1.Valor_Transacao ELSE 0 END) AS Valor_Resgate
    FROM {TABLE_NAME} T1
    WHERE T1."Nº" IN ({placeholders})
    {where_periodo_clause}
    GROUP BY
        {group_by_cols}
    ORDER BY
        {order_by_cols};
    """
    
    return execute_query(query, tuple(params))


def get_titulos_por_periodo(
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
    titulos: Optional[List[str]] = None,
    tipo_operacao: Optional[str] = None  # "Vendas", "Resgates" ou None (ambos)
) -> List[Dict[str, Any]]:
    """
    Retorna todos os registros filtrados por período, título(s) e tipo de operação.
    """
    query = f"SELECT * FROM {TABLE_NAME} WHERE 1=1"
    params = []

    # --- Filtro de período ---
    if data_inicio:
        query += " AND Período >= ?"
        params.append(data_inicio)
    if data_fim:
        query += " AND Período <= ?"
        params.append(data_fim)

    # --- Filtro por múltiplos títulos ---
    if titulos:
        placeholders = ", ".join(["?"] * len(titulos))
        query += f" AND Titulo_Acao IN ({placeholders})"
        params.extend(titulos)

    # --- Filtro de tipo de operação ---
    if tipo_operacao:
        query += " AND Tipo_Operacao = ?"
        params.append(tipo_operacao.capitalize())  # Mantém padrão (Venda / Resgate)

    query += " ORDER BY Período ASC"

    print(params)
    print(query)

    return execute_query(query, tuple(params))