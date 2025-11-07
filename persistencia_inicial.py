import pandas as pd
import sqlite3
import sys

# Define o caminho COMPLETO do arquivo Excel.
NOME_ARQUIVO_EXCEL = r'C:\Users\thiago.migliorati\OneDrive - JSL SA\Documentos\codigos_atualizados_git\projeto_api_case_data_engineer\bases\Séries Temporais - Tesouro Direto - Tratada.xlsx'

# Define o nome do banco de dados e da tabela
NOME_BANCO_DADOS = 'tesouro_direto_transformado_v3_db.sqlite'
NOME_TABELA_SQLITE = 'transacoes_tesouro_final'

def criar_conexao(db_file):
    """Cria uma conexão com o banco de dados SQLite especificado."""
    try:
        conn = sqlite3.connect(db_file)
        return conn
    except sqlite3.Error as e:
        print(f"Erro ao conectar ao banco de dados: {e}")
        return None

def transformar_dados(df_original):
    """
    Executa a operação de melt (unpivot) e adiciona um ID único.
    """
    print("Iniciando a transformação e geração do ID único...")

    id_vars = ["Nº", "Período"]
    columns_to_melt = [col for col in df_original.columns if col not in id_vars]
    df = df_original[id_vars + columns_to_melt].copy()
    
    # 1. Melt (Unpivot)
    df_melted = df.melt(
        id_vars=id_vars,
        value_vars=columns_to_melt,
        var_name='Nome_Completo',
        value_name='Valor'
    ).dropna(subset=['Valor'])

    # 2. Separação e Classificação
    df_melted['Titulo_Base'] = df_melted['Nome_Completo'].str.replace('UPDATE ', '')
    df_melted['Tipo_Operacao'] = df_melted['Nome_Completo'].apply(
        lambda x: 'Vendas' if 'Vendas' in x else 'Resgates'
    )
    df_melted['Titulo_Acao'] = df_melted['Nome_Completo'].str.split(' - ').str[-1]
    df_melted['Titulo_Acao'] = df_melted['Titulo_Acao'].str.replace('UPDATE ', '')
    df_melted['Campo'] = df_melted['Nome_Completo'].apply(
        lambda x: 'Data_Atualizacao' if 'UPDATE' in x else 'Valor_Transacao'
    )

    # 3. Pivot para juntar Data e Valor
    df_final = df_melted.pivot_table(
        index=["Nº", "Período", "Titulo_Base", "Tipo_Operacao", "Titulo_Acao"],
        columns="Campo",
        values="Valor",
        aggfunc='first'
    ).reset_index()

    df_final.columns.name = None
    
    # 4. Geração do ID ÚNICO (INCREMENTAL)
    # Insere uma coluna 'id' como primeira coluna (posição 0)
    # O range começa em 1 e vai até o número total de linhas
    df_final.insert(0, 'id', range(1, 1 + len(df_final)))
    
    print(f"ID único gerado para {len(df_final)} linhas.")
    
    # 5. Limpeza Final e Seleção de Colunas
    
    df_final['Data_Atualizacao'] = pd.to_datetime(df_final['Data_Atualizacao'], errors='coerce')
    df_final['Valor_Transacao'] = pd.to_numeric(df_final['Valor_Transacao'], errors='coerce')
    
    # Adicionamos 'id' às colunas finais
    colunas_finais = ['id', 'Nº', 'Período', 'Tipo_Operacao', 'Titulo_Acao', 'Valor_Transacao', 'Data_Atualizacao']
    df_final = df_final[colunas_finais]

    print(f"Transformação e geração de ID concluídas. DataFrame final tem {len(df_final)} linhas.")
    
    return df_final

def importar_dados_e_transformar():
    """Função principal que executa o processo de importação e transformação."""
    
    print(f"Iniciando a leitura de '{NOME_ARQUIVO_EXCEL}'...")

    # 1. Leitura do arquivo Excel
    try:
        df_original = pd.read_excel(NOME_ARQUIVO_EXCEL, sheet_name=0) 
        print(f"Arquivo lido com sucesso. Total de {len(df_original)} linhas originais.")
    except FileNotFoundError:
        print(f"ERRO: Arquivo '{NOME_ARQUIVO_EXCEL}' não encontrado.")
        return
    except Exception as e:
        print(f"ERRO ao ler o arquivo Excel: {e}")
        return

    # 2. Transformação dos dados e geração do ID
    df_transformado = transformar_dados(df_original)

    # 3. Conexão com o banco de dados
    conn = criar_conexao(NOME_BANCO_DADOS)
    if conn is None:
        return

    # 4. Inserir os dados transformados no SQLite
    try:
        # Quando usamos index=False, o Pandas não usa o índice do DF, mas como 
        # criamos uma coluna 'id' explícita, ele será inserido no banco.
        df_transformado.to_sql(NOME_TABELA_SQLITE, conn, if_exists='replace', index=False)
        
        # Opcionalmente, podemos adicionar a restrição de chave primária na coluna 'id'
        # após a inserção, se não for feito na criação da tabela.
        conn.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS idx_id ON {NOME_TABELA_SQLITE} (id)")
        conn.commit()
        
        print("-" * 60)
        print(f"✅ Dados transformados e com ID único importados com sucesso!")
        print(f"Tabela: '{NOME_TABELA_SQLITE}' no banco: '{NOME_BANCO_DADOS}'.")
        print("-" * 60)

    except sqlite3.Error as e:
        print(f"ERRO ao inserir dados no SQLite: {e}")
    finally:
        if conn:
            conn.close()

def main():
    """Função principal que executa o processo de importação e transformação."""
    importar_dados_e_transformar()

# Ponto de entrada do script
if __name__ == "__main__":
    main()