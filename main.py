# main.py
from fastapi import FastAPI, HTTPException, Depends, Query, Path
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from pydantic import BaseModel, Field
from typing import Optional, Literal, List, Any, Union, Dict
from datetime import datetime, timedelta
from itertools import groupby # Necessário para agrupar o resultado do banco
import database as db  # Seu módulo com funções de banco de dados

# ----------------------------------------------------------
# Configuração da aplicação
# ----------------------------------------------------------
app = FastAPI(
    title="API Tesouro Direto - CRUD com Autenticação JWT",
    description="API para gerenciar transações do Tesouro Direto com login e autenticação JWT (expiração).",
    version="2.0.0"
)

# ----------------------------------------------------------
# Configurações do JWT
# ----------------------------------------------------------
SECRET_KEY = "chave_super_secreta_123"  # ⚠️ use variável de ambiente em produção
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 52560000000  # muito tempo

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")

# Usuário fixo de exemplo (poderia vir do banco)
FAKE_USER = {
    "username": "admin",
    "password": "12345"  # senha fictícia
}

# ----------------------------------------------------------
# Funções auxiliares para JWT
# ----------------------------------------------------------
def criar_token_acesso(data: dict, expires_delta: Optional[timedelta] = None):
    """Cria um token JWT com expiração."""
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verificar_token(token: str = Depends(oauth2_scheme)):
    """Valida o token JWT e retorna o usuário autenticado."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Token inválido.")
        return username
    except JWTError:
        raise HTTPException(status_code=401, detail="Token expirado ou inválido.")

# ----------------------------------------------------------
# Schemas Pydantic (Modelos de Dados)
# ----------------------------------------------------------
class TokenResponse(BaseModel):
    access_token: str
    token_type: str

class TituloCreate(BaseModel):
    numero: int
    categoria_titulo: str
    mês: int = Field(..., ge=1, le=12)
    ano: int = Field(..., ge=1900)
    ação: Literal["Vendas", "Resgates"]
    valor: float = Field(..., gt=0)

class TituloUpdate(BaseModel):
    numero: Optional[int] = None
    mês: Optional[int] = None
    ano: Optional[int] = None
    ação: Optional[Literal["Vendas", "Resgates"]] = None
    valor: float = Field(..., gt=0)

class TituloResponse(BaseModel):
    id: int
    Nº: int = Field(..., alias="Nº")
    Período: str
    Tipo_Operacao: Literal["Vendas", "Resgates"]
    Titulo_Acao: str
    Valor_Transacao: float
    Data_Atualizacao: str

    class Config:
        populate_by_name = True

class TituloHistoryGroupedResponse(BaseModel):
    """Modelo para a resposta quando os dados são agrupados por ano."""
    Ano: int
    Titulo_Acao: str
    Tipo_Operacao: Literal["Vendas", "Resgates"]
    Soma_Valores: float

class TituloPeriodoResponse(BaseModel):
    id: int
    Nº: int = Field(..., alias="Nº")
    Período: str
    Tipo_Operacao: Literal["Vendas", "Resgates"]
    Titulo_Acao: str
    Valor_Transacao: float
    Data_Atualizacao: str

    class Config:
        populate_by_name = True

# --- Schemas para Comparação

class ComparisonValue(BaseModel):
    # O banco agora retorna "Titulo_Numero", que mapeamos para o campo de saída "id"
    id: int = Field(..., alias="Titulo_Numero") 
    # Mapeamos o nome da coluna do DB "Titulo_Acao" para o nome de saída "categoria_titulo"
    categoria_titulo: str = Field(..., alias="Titulo_Acao")
    valor_venda: float = Field(..., alias="Valor_Venda")
    valor_resgate: float = Field(..., alias="Valor_Resgate")

    class Config:
        # Permite que o Pydantic use os nomes de colunas do DB (os aliases)
        populate_by_name = True

class ComparisonResponseNoGroup(BaseModel):
    Ano: int
    Mes: int
    valores: List[ComparisonValue]

class ComparisonResponseGrouped(BaseModel):
    Ano: int
    valores: List[ComparisonValue]

# --- Função de Parse de Parâmetros de Filtro (Existente) ---
class TitulosFiltroParams(BaseModel):
    data_inicio: datetime
    data_fim: datetime
    titulos: Optional[List[str]] = None
    tipo_operacao: Optional[Literal["Vendas", "Resgates", "ambos"]] = "ambos"

def get_filtros_params(
    data_inicio: datetime = Query(...),
    data_fim: datetime = Query(...),
    titulos: Optional[List[str]] = Query(None),
    tipo_operacao: Optional[Literal["Vendas", "Resgates", "ambos"]] = Query("ambos")
) -> TitulosFiltroParams:
    return TitulosFiltroParams(
        data_inicio=data_inicio, data_fim=data_fim, titulos=titulos, tipo_operacao=tipo_operacao
    )

# ----------------------------------------------------------
# Endpoint de Login (gera token JWT)
# ----------------------------------------------------------
@app.post("/login", response_model=TokenResponse, tags=["Autenticação"])
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """
    Gera um token JWT ao fazer login com usuário e senha.
    """
    if form_data.username != FAKE_USER["username"] or form_data.password != FAKE_USER["password"]:
        raise HTTPException(status_code=401, detail="Usuário ou senha inválidos.")
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = criar_token_acesso(
        data={"sub": form_data.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

# ----------------------------------------------------------
# Endpoints protegidos
# ----------------------------------------------------------

@app.get(
    "/titulo_tesouro/{titulo_numero}", 
    response_model=List[Union[TituloResponse, TituloHistoryGroupedResponse]], 
    tags=["Consultas"],
    summary="Busca histórico detalhado ou agrupado por ano de um título usando seu número (Nº)."
)
def buscar_historico_titulo(
    titulo_numero: int = Path(..., description="Número (Nº) do título para o qual buscar o histórico."),
    data_inicio: Optional[datetime] = Query(None, description="Início do período de filtro (YYYY-MM-DDTHH:MM:SS)."),
    data_fim: Optional[datetime] = Query(None, description="Fim do período de filtro (YYYY-MM-DDTHH:MM:SS)."),
    group_by: Optional[Literal["ano"]] = Query(None, alias="group_by", description="Se 'ano', retorna a soma dos valores agrupados por ano."),
    usuario: str = Depends(verificar_token)
):
    """
    Retorna o histórico de transações de um título específico, filtrando pela coluna "Nº".
    Se 'group_by=ano' for fornecido, retorna a soma dos valores agrupados por ano.
    """
    
    # Validação de data, se ambas estiverem presentes
    if data_inicio and data_fim and data_inicio > data_fim:
        raise HTTPException(status_code=400, detail="data_inicio não pode ser maior que data_fim.")

    # Formatar datas para string (compatível com SQLite) e determinar agrupamento
    data_inicio_str = str(data_inicio) if data_inicio else None
    data_fim_str = str(data_fim) if data_fim else None
    group_by_ano_bool = group_by == "ano"
    
    try:
        resultados = db.get_titulo_history(
            titulo_numero=titulo_numero,
            data_inicio=data_inicio_str,
            data_fim=data_fim_str,
            group_by_ano=group_by_ano_bool
        )
        
        if not resultados:
            raise HTTPException(status_code=404, detail=f"Nenhum registro encontrado para o título com Nº {titulo_numero} nos filtros fornecidos.")
            
        return resultados
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao buscar histórico: {e}")

@app.get(
    "/titulo_tesouro/comparar/",
    response_model=List[Union[ComparisonResponseNoGroup, ComparisonResponseGrouped]],
    tags=["Consultas"],
    summary="Compara o histórico de transações de múltiplos títulos (pelo Nº)."
)
def comparar_titulos(
    ids: List[int] = Query(..., description="Lista de números (Nº) dos títulos a serem comparados."),
    data_inicio: Optional[datetime] = Query(None, description="Início do período de filtro (YYYY-MM-DDTHH:MM:SS)."),
    data_fim: Optional[datetime] = Query(None, description="Fim do período de filtro (YYYY-MM-DDTHH:MM:SS)."),
    group_by: Optional[Literal["ano"]] = Query(None, alias="group_by", description="Se 'ano', retorna a soma dos valores agrupados por ano."),
    usuario: str = Depends(verificar_token)
):
    """
    Compara o histórico de Vendas e Resgates de múltiplos títulos (pelo Nº) em um período.
    O retorno é estruturado por período (Ano/Mês ou apenas Ano), com os valores de cada título aninhados.
    """
    
    if not ids:
        raise HTTPException(status_code=400, detail="A lista de IDs (Nº dos títulos) é obrigatória.")

    if data_inicio and data_fim and data_inicio > data_fim:
        raise HTTPException(status_code=400, detail="data_inicio não pode ser maior que data_fim.")

    # Formatar datas para string (compatível com SQLite) e determinar agrupamento
    data_inicio_str = str(data_inicio) if data_inicio else None
    data_fim_str = str(data_fim) if data_fim else None
    group_by_ano_bool = group_by == "ano"
    
    try:
        # 1. Buscar os dados pivotados do banco
        flat_results = db.get_comparison_data(
            titulo_numeros=ids,
            data_inicio=data_inicio_str,
            data_fim=data_fim_str,
            group_by_ano=group_by_ano_bool
        )
        
        if not flat_results:
            raise HTTPException(status_code=404, detail="Nenhum dado encontrado para a comparação com os filtros fornecidos.")
            
        # 2. Reestruturar os dados planos para o formato aninhado
        
        final_comparison_data = []
        
        # Define a chave de agrupamento: (Ano, Mes) ou (Ano)
        key_func = lambda x: x['Ano'] if group_by_ano_bool else (x['Ano'], x['Mes'])
        
        # Agrupa os resultados por período
        for key, group in groupby(flat_results, key=key_func):
            period_group = list(group)
            
            # Converte os resultados do grupo para o modelo ComparisonValue
            valores_comparacao = []
            for item in period_group:
                # O Pydantic fará o mapeamento usando os aliases (ex: Titulo_Numero -> id)
                value_model = ComparisonValue.model_validate(item)
                valores_comparacao.append(value_model)

            # Cria o objeto de resposta do período
            if group_by_ano_bool:
                response_model = ComparisonResponseGrouped(
                    Ano=key,
                    valores=valores_comparacao
                )
            else:
                ano, mes = key
                response_model = ComparisonResponseNoGroup(
                    Ano=ano,
                    Mes=mes,
                    valores=valores_comparacao
                )
            
            final_comparison_data.append(response_model)

        return final_comparison_data
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao processar a comparação de títulos: {e}")


@app.post("/titulo_tesouro", response_model=TituloResponse, status_code=201, tags=["CRUD"])
def adicionar_titulo(titulo: TituloCreate, usuario: str = Depends(verificar_token)):
    """Adiciona um novo título (necessita autenticação)."""
    try:
        new_record = db.insert_titulo(titulo.model_dump())
        return new_record
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao inserir título: {e}")

@app.put("/titulo_tesouro/{titulo_id}", response_model=TituloResponse, tags=["CRUD"])
def atualizar_titulo(titulo_id: int, updates: TituloUpdate, usuario: str = Depends(verificar_token)):
    """Atualiza um título (necessita autenticação)."""
    update_data = updates.model_dump(exclude_none=True)
    
    rows_affected = db.update_titulo(titulo_id, update_data)
    if rows_affected == 0:
        raise HTTPException(status_code=404, detail="Título não encontrado ou sem alterações.")
    updated_record = db.execute_query(f"SELECT * FROM {db.TABLE_NAME} WHERE id = ?", (titulo_id,))
    return updated_record[0]

@app.delete("/titulo_tesouro/{titulo_id}", tags=["CRUD"])
def remover_titulo(titulo_id: int, usuario: str = Depends(verificar_token)):
    """Remove um título (necessita autenticação)."""
    rows_affected = db.delete_titulo(titulo_id)
    if rows_affected == 0:
        raise HTTPException(status_code=404, detail=f"Título com ID {titulo_id} não encontrado.")
    return {"message": f"Título com ID {titulo_id} removido com sucesso."}

@app.get("/titulos_periodo", response_model=List[TituloPeriodoResponse], tags=["Consultas"])
def listar_titulos_periodo(
    filtros: TitulosFiltroParams = Depends(get_filtros_params),
    usuario: str = Depends(verificar_token)
):
    """Lista registros de títulos em um intervalo de tempo (necessita autenticação)."""
    if filtros.data_inicio > filtros.data_fim:
        raise HTTPException(status_code=400, detail="data_inicio não pode ser maior que data_fim.")
    
    tipo_op = None if filtros.tipo_operacao == "ambos" else filtros.tipo_operacao
    try:
        resultados = db.get_titulos_por_periodo(
            data_inicio=str(filtros.data_inicio),
            data_fim=str(filtros.data_fim),
            titulos=filtros.titulos,
            tipo_operacao=tipo_op
        )
        if not resultados:
            raise HTTPException(status_code=404, detail="Nenhum registro encontrado.")
        return resultados
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao buscar registros: {e}")

# ----------------------------------------------------------
# Execução
# ----------------------------------------------------------
# Rodar com:
# uvicorn main:app --reload
# ----------------------------------------------------------