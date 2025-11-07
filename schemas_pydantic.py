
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
